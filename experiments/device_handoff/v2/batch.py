"""Run the unchanged H1 workflow concurrently on separate controllers and one rack."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
from threading import Barrier

from ...capabilities.v3.channel import channel
from ...capabilities.v3.run import frozen
from ..v1.workflow import Experiment
from ..v1.measurement import require
from .shared import Adapter, Board, Receiver, SCENES


class Line(Experiment):
    def __init__(self, step, board, i, settings):
        self.index = i
        self.board = board
        self.token = None
        self.ready = self.grant = self.until = None
        self.challenge = "clean"
        self.link = Adapter(board, self)
        super().__init__(step, self.link, Receiver(board, self), **settings)

    def seat(self):
        self.board.enter(self)
        super().seat()

    def put_back(self, cabinet):
        super().put_back(cabinet)
        d = self.mobile.state
        require(
            d["slots"]["reader"] == "empty"
            and not d["grip"]
            and d["returned"]
            == self.mobile.item
            == self.store.get(self.mobile.order)["returned"],
            "unverified_return",
        )
        self.board.depart(self, False)

    def launch(self, start):
        try:
            start.wait(timeout=20)
            return self.run()
        finally:
            self.board.finish(self)


@contextmanager
def workers():
    with ExitStack() as stack:
        parameters = frozen()
        controls = [stack.enter_context(channel(parameters)) for _ in range(4)]
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=4))

        def batch(path, orders, scene="clean"):
            if (
                not 2 <= len(orders) <= 4
                or scene not in SCENES
                or (scene != "clean" and len(orders) != 4)
            ):
                raise ValueError("batch profile")
            board = Board(path, len(orders), scene)
            jobs = [
                Line(controls[i], board, i, settings)
                for i, settings in enumerate(orders)
            ]
            if len({j.mobile.item for j in jobs}) != len(jobs):
                raise ValueError("ambiguous sample")
            board.connect()
            try:
                start = Barrier(len(jobs))
                futures = [pool.submit(j.launch, start) for j in jobs]
                for future in futures:
                    future.result()
                return jobs
            finally:
                board.close()

        yield batch, controls[0]
