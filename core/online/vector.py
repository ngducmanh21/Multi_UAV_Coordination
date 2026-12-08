"""Synchronous CPU simulator workers; inference stays batched in the trainer."""

import multiprocessing as mp
from .campus_learning import make_env


def _serve(pipe, config, version=None):
    env = make_env(config, version)
    try:
        while True:
            name, payload = pipe.recv()
            if name == "close":
                break
            try:
                if name == "reset":
                    env = make_env(payload, version)
                    result = env.observe()
                else:
                    result = getattr(env, name)(*payload)
                pipe.send((True, result))
            except Exception as error:
                pipe.send((False, repr(error)))
    except EOFError:
        pass
    finally:
        pipe.close()


class VectorEnv:
    def __init__(self, configs, processes=False, observation_version=None):
        self.observation_version = observation_version
        self.processes = processes
        self.connections, self.workers = [], []
        self.envs = []
        if processes:
            ctx = mp.get_context("spawn")
            for config in configs:
                parent, child = ctx.Pipe()
                worker = ctx.Process(target=_serve, args=(child, config, observation_version), daemon=True)
                worker.start()
                child.close()
                self.connections.append(parent)
                self.workers.append(worker)
        else:
            self.envs = [make_env(c, observation_version) for c in configs]

    def call(self, name, payloads):
        if self.processes:
            for connection, payload in zip(self.connections, payloads):
                connection.send((name, payload))
            results = []
            for connection in self.connections:
                if not connection.poll(120):
                    raise TimeoutError("Simulator worker timeout")
                ok, value = connection.recv()
                if not ok:
                    raise RuntimeError(value)
                results.append(value)
            return results
        return [
            getattr(env, name)(*payload) for env, payload in zip(self.envs, payloads)
        ]

    def prepare(self):
        return self.call("prepare", [()] * len(self))

    def step(self, actions):
        return self.call("step", [(a,) for a in actions])

    def reset_one(self, index, config):
        if self.processes:
            connection = self.connections[index]
            connection.send(("reset", config))
            if not connection.poll(120):
                raise TimeoutError("Simulator reset timeout")
            ok, value = connection.recv()
            if not ok:
                raise RuntimeError(value)
            return value
        self.envs[index] = make_env(config, self.observation_version)
        return self.envs[index].observe()

    def __len__(self):
        return len(self.connections) if self.processes else len(self.envs)

    def add_event(self, index, event):
        if not self.processes:
            return self.envs[index].add_event(event)
        connection = self.connections[index]
        connection.send(("add_event", (event,)))
        if not connection.poll(120):
            raise TimeoutError("Simulator event timeout")
        ok, value = connection.recv()
        if not ok:
            raise RuntimeError(value)
        return value

    def close(self):
        for connection in self.connections:
            try:
                connection.send(("close", None))
            except (BrokenPipeError, EOFError, OSError):
                pass
            connection.close()
        for worker in self.workers:
            worker.join(5)
            if worker.is_alive():
                worker.terminate()
                worker.join()
