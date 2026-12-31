"""Post-freeze diagnostic. Delay the first release signal in the fixture only."""

import json

from .v1.run import LOCK, code, sha, worker


def probe():
    policy = json.loads(LOCK.read_text())["selected"][2]
    frozen = json.loads(LOCK.read_text())["files"][f"policies/mobile_order/{policy}.py"]
    assert sha(code(policy)) == frozen["sha256"]
    # No contact with validation samples. Hold everything else fixed.
    from .v1.station import Room

    with worker(policy) as send:
        for delay in range(11):
            room = Room(53, "routine")
            command = send(job=room.job)
            requests = 0
            for step in range(1, 201):
                reply = room.event(*command)
                if command[0] == "LOG02" and len(room.saved) == 1:
                    room.wait = delay
                if command[0] == "DEV03" and len(room.saved) == 1:
                    requests += 1
                if room.stage in ("finished", "stopped"):
                    break
                command = send(reply=reply)
            assert room.stage in ("finished", "stopped")
            yield dict(
                denials_before_release=delay,
                first_station_queries=requests,
                steps=step,
                completed=room.finished,
                owner=room.owner,
                starts=len(room.accepted),
                unique=len(set(room.accepted)),
                posted=len(room.posted),
            )


if __name__ == "__main__":
    print(json.dumps(list(probe()), indent=2))
