#define _WINSOCK_DEPRECATED_NO_WARNINGS
#include <iostream>
#include <vector>
#include <map>
#include <string>
#include <cstring>
#include <algorithm>
#include <random>
#include <winsock2.h>
#include <ws2tcpip.h>

#pragma comment(lib, "ws2_32.lib")

using namespace std;

#pragma pack(push, 1)
struct NcUdpHeader {
    uint32_t magic;
    uint16_t genId;
    uint16_t pktIndex;
    uint8_t  isCoded;
    uint8_t  pairIndex;
    uint16_t payloadLen;
};
#pragma pack(pop)

static const uint32_t NC_MAGIC = 0x4E433233;

struct CodedEntry {
    uint16_t codedIdx;
    uint8_t  pairIdx;
    vector<uint8_t> data;
};

struct GenerationState {
    map<uint16_t, vector<uint8_t>> origPackets;
    vector<CodedEntry> codedPackets;
    int droppedOrig = 0;
    int recoveredOrig = 0;
};

vector<uint8_t> xorBuffers(const vector<uint8_t>& a, const vector<uint8_t>& b) {
    size_t len = max(a.size(), b.size());
    vector<uint8_t> out(len, 0);
    for (size_t i = 0; i < len; ++i) {
        uint8_t va = (i < a.size()) ? a[i] : 0;
        uint8_t vb = (i < b.size()) ? b[i] : 0;
        out[i] = va ^ vb;
    }
    return out;
}

void attemptRecovery(uint16_t genId, GenerationState& state) {
    bool progress = true;
    while (progress) {
        progress = false;
        for (const auto& ce : state.codedPackets) {
            uint16_t idxA = ce.codedIdx;
            uint16_t idxB = static_cast<uint16_t>(ce.pairIdx);

            bool hasA = (state.origPackets.find(idxA) != state.origPackets.end());
            bool hasB = (state.origPackets.find(idxB) != state.origPackets.end());

            if (!hasA && hasB) {
                vector<uint8_t> recA = xorBuffers(ce.data, state.origPackets[idxB]);
                state.origPackets[idxA] = recA;
                state.recoveredOrig++;
                progress = true;
                string msg(recA.begin(), recA.end());
                cout << "  [RECOVERED] Gen " << genId << " | P[" << idxA << "] from C[" << idxA << "] ^ P[" << idxB << "] -> " << msg << "\n";
            }
            else if (hasA && !hasB) {
                vector<uint8_t> recB = xorBuffers(ce.data, state.origPackets[idxA]);
                state.origPackets[idxB] = recB;
                state.recoveredOrig++;
                progress = true;
                string msg(recB.begin(), recB.end());
                cout << "  [RECOVERED] Gen " << genId << " | P[" << idxB << "] from C[" << idxA << "] ^ P[" << idxA << "] -> " << msg << "\n";
            }
        }
    }
}

int main() {
    WSADATA wsaData;
    if (WSAStartup(MAKEWORD(2, 2), &wsaData) != 0) {
        cerr << "WSAStartup failed.\n";
        return 1;
    }

    SOCKET sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (sock == INVALID_SOCKET) {
        cerr << "Socket creation failed.\n";
        WSACleanup();
        return 1;
    }

    int port = 9009;
    double dropPct = 25.0;

    cout << "=== Intra-Session Network Coding UDP RECEIVER ===\n";
    cout << "Enter simulated packet loss % (0 to 80, e.g., 25): ";
    cin >> dropPct;
    if (dropPct < 0.0) dropPct = 0.0;
    if (dropPct > 80.0) dropPct = 80.0;

    sockaddr_in bindAddr{};
    bindAddr.sin_family = AF_INET;
    bindAddr.sin_addr.s_addr = INADDR_ANY;
    bindAddr.sin_port = htons(static_cast<u_short>(port));

    if (bind(sock, reinterpret_cast<const sockaddr*>(&bindAddr), sizeof(bindAddr)) == SOCKET_ERROR) {
        cerr << "Bind failed on port " << port << ".\n";
        closesocket(sock);
        WSACleanup();
        return 1;
    }

    DWORD timeoutMs = 4000;
    setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&timeoutMs), sizeof(timeoutMs));

    random_device rd;
    mt19937 rng(rd());
    uniform_real_distribution<double> dist(0.0, 100.0);

    map<uint16_t, GenerationState> sessions;
    bool sawTraffic = false;

    cout << "Listening on UDP port " << port << "... Start NC_Sender now.\n\n";

    while (true) {
        char buf[2048];
        sockaddr_in fromAddr{};
        int fromLen = sizeof(fromAddr);

        int n = recvfrom(sock, buf, sizeof(buf), 0, reinterpret_cast<sockaddr*>(&fromAddr), &fromLen);
        if (n == SOCKET_ERROR) {
            int err = WSAGetLastError();
            if (err == WSAETIMEDOUT && sawTraffic) break;
            if (err == WSAETIMEDOUT) continue;
            cerr << "recvfrom failed: " << err << "\n";
            break;
        }

        if (n < static_cast<int>(sizeof(NcUdpHeader))) continue;

        NcUdpHeader hdr{};
        memcpy(&hdr, buf, sizeof(NcUdpHeader));
        if (ntohl(hdr.magic) != NC_MAGIC) continue;

        sawTraffic = true;
        uint16_t genId = ntohs(hdr.genId);
        uint16_t pktIdx = ntohs(hdr.pktIndex);
        uint16_t pLen = ntohs(hdr.payloadLen);
        if (static_cast<int>(sizeof(NcUdpHeader) + pLen) > n) continue;

        vector<uint8_t> payload(buf + sizeof(NcUdpHeader), buf + sizeof(NcUdpHeader) + pLen);
        GenerationState& st = sessions[genId];

        if (dist(rng) < dropPct) {
            if (hdr.isCoded == 0) {
                st.droppedOrig++;
                cout << "[DROP] Gen " << genId << " | Original P[" << pktIdx << "]\n";
            }
            else {
                cout << "[DROP] Gen " << genId << " | Coded C[" << pktIdx << "]\n";
            }
            continue;
        }

        if (hdr.isCoded == 0) {
            st.origPackets[pktIdx] = payload;
            cout << "[RX]   Gen " << genId << " | Original P[" << pktIdx << "]\n";
        }
        else {
            st.codedPackets.push_back({ pktIdx, hdr.pairIndex, payload });
            cout << "[RX]   Gen " << genId << " | Coded C[" << pktIdx << "] = P[" << pktIdx << "] ^ P[" << static_cast<int>(hdr.pairIndex) << "]\n";
        }

        attemptRecovery(genId, st);
    }

    cout << "\n=== SESSION SUMMARY ===\n";
    int sumDropped = 0, sumRecovered = 0;
    for (const auto& kv : sessions) {
        sumDropped += kv.second.droppedOrig;
        sumRecovered += kv.second.recoveredOrig;
        cout << "Gen #" << kv.first
            << " | Orig Available: " << kv.second.origPackets.size()
            << " | Dropped: " << kv.second.droppedOrig
            << " | Recovered: " << kv.second.recoveredOrig << "\n";
    }
    cout << "Total Original Dropped  : " << sumDropped << "\n";
    cout << "Total Recovered via NC  : " << sumRecovered << "\n";

    closesocket(sock);
    WSACleanup();
    system("pause");
    return 0;
}