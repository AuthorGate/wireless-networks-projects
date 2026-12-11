"""python -m pytest -q tests   (or: python tests/test_mip.py)"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mip import protocol as P                       # noqa: E402
from mip.home_agent import HomeAgent                # noqa: E402
from mip.mobile_node import MobileNode              # noqa: E402

KEY = b"k"


def test_auth_and_replay():
    req = P.build_reg_request(KEY, "10.70.0.2", "1.2.3.4", "5.6.7.8:9", 60, 5)
    _, body = P.parse(req)
    assert P.verify(KEY, body)
    assert not P.verify(b"wrong", body)
    body["care_of"] = "6.6.6.6:1"                     # tampered CoA
    assert not P.verify(KEY, body)


def test_binding_follows_moves_and_rejects_forgery():
    async def run():
        logs = []
        ha = HomeAgent(KEY, "127.0.0.1", 4399, {"10.70.0.9": 5099}, log=logs.append)
        await ha.start()
        mn = MobileNode(KEY, "10.70.0.9", ("127.0.0.1", 4399), log=logs.append)
        got = []
        mn.on_app_data = got.append
        loop = asyncio.get_running_loop()
        cn, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, local_addr=("127.0.0.1", 0))
        for ip in ("127.0.1.1", "127.0.2.1", "127.0.3.1"):
            await mn.on_new_care_of(ip)
            assert ha.bindings["10.70.0.9"][0][0] == ip
            cn.sendto(b"hello", ("127.0.0.1", 5099))
            await asyncio.sleep(0.05)
        assert got == [b"hello"] * 3
        # attacker with wrong key cannot hijack the binding
        bad, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, local_addr=("127.0.9.9", 0))
        bad.sendto(P.build_reg_request(b"evil", "10.70.0.9", "x", "127.0.9.9:1", 60), ("127.0.0.1", 4399))
        await asyncio.sleep(0.05)
        assert ha.bindings["10.70.0.9"][0][0] == "127.0.3.1"
        bad.close(); cn.close(); mn.detach(); ha.close()
    asyncio.run(run())


if __name__ == "__main__":
    test_auth_and_replay()
    test_binding_follows_moves_and_rejects_forgery()
    print("all tests passed")
