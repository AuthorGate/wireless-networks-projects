#define _WINSOCK_DEPRECATED_NO_WARNINGS
#include <iostream>
#include <vector>
#include <string>
#include <cstring>
#include <algorithm>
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

bool sendNcPacket(
    SOCKET sock,
    const sockaddr_in& destAddr,
    uint16_t genId,
    uint16_t pktIndex,
    uint8_t isCoded,
    uint8_t pairIndex,
    const vector<uint8_t>& payload
) {
    NcUdpHeader hdr{};
    hdr.magic = htonl(NC_MAGIC);
    hdr.genId = htons(genId);
    hdr.pktIndex = htons(pktIndex);
    hdr.isCoded = isCoded;
    hdr.pairIndex = pairIndex;
    hdr.payloadLen = htons(static_cast<uint16_t>(payload.size()));

    vector<char> wire(sizeof(NcUdpHeader) + payload.size());
    memcpy(wire.data(), &hdr, sizeof(NcUdpHeader));
    if (!payload.empty()) {
        memcpy(wire.data() + sizeof(NcUdpHeader), payload.data(), payload.size());
    }

    int sent = sendto(
        sock,
        wire.data(),
        static_cast<int>(wire.size()),
        0,
        reinterpret_cast<const sockaddr*>(&destAddr),
        sizeof(destAddr)
    );
    return sent == static_cast<int>(wire.size());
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

    string targetIp = "127.0.0.1";
    int port = 9009;
    int numGens = 3;
    int pktsPerGen = 4;

    cout << "=== Intra-Session Network Coding UDP SENDER ===\n";
    cout << "Target IP (press Enter for 127.0.0.1): ";
    string ipLine;
    getline(cin, ipLine);
    if (!ipLine.empty()) targetIp = ipLine;

    cout << "Number of generations (e.g., 3): ";
    cin >> numGens;

    cout << "Original packets per generation (e.g., 4): ";
    cin >> pktsPerGen;

    if (numGens < 1 || pktsPerGen < 2) {
        cout << "Invalid inputs.\n";
        closesocket(sock);
        WSACleanup();
        return 1;
    }

    sockaddr_in destAddr{};
    destAddr.sin_family = AF_INET;
    destAddr.sin_port = htons(static_cast<u_short>(port));
    inet_pton(AF_INET, targetIp.c_str(), &destAddr.sin_addr);

    int sentCount = 0;

    for (int g = 1; g <= numGens; ++g) {
        vector<vector<uint8_t>> orig(pktsPerGen);
        cout << "\n--- Generation #" << g << " ---\n";

        for (int i = 0; i < pktsPerGen; ++i) {
            string msg = "G" + to_string(g) + "_PKT" + to_string(i);
            orig[i] = vector<uint8_t>(msg.begin(), msg.end());
            if (sendNcPacket(sock, destAddr, static_cast<uint16_t>(g), static_cast<uint16_t>(i), 0, 0, orig[i])) {
                sentCount++;
                cout << "[TX] Gen " << g << " | Original P[" << i << "]\n";
            }
            Sleep(25);
        }

        for (int c = 0; c < pktsPerGen; ++c) {
            int nextIdx = (c + 1) % pktsPerGen;
            vector<uint8_t> coded = xorBuffers(orig[c], orig[nextIdx]);
            if (sendNcPacket(sock, destAddr, static_cast<uint16_t>(g), static_cast<uint16_t>(c), 1, static_cast<uint8_t>(nextIdx), coded)) {
                sentCount++;
                cout << "[TX] Gen " << g << " | Coded C[" << c << "] = P[" << c << "] ^ P[" << nextIdx << "]\n";
            }
            Sleep(25);
        }
    }

    cout << "\nDone. Total UDP packets sent: " << sentCount << "\n";

    closesocket(sock);
    WSACleanup();
    return 0;
}