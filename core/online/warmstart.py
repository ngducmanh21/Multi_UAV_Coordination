"""Optional supervised initialization from the declared reservation heuristic.

Only training seeds are used. PPO still samples and learns its own actions;
there is no heuristic substitution at inference. Cost is reported separately.
"""

import random
import time
import torch
from .environment import scenario
from .campus_learning import make_env
from .events import training_events
from .learning import tensors


def initialize_actor(model, args, episodes, epochs=30):
    started = time.perf_counter()
    batches = []
    steps = decisions = 0
    for episode in range(episodes):
        env = make_env(
            scenario(
                seed=7000000 + args.seed * 10000 + episode,
                uavs=args.uavs,
                orders=args.orders,
                horizon=args.horizon,
                map_id=args.map_id,
                dispatcher=args.dispatcher,
            ),
            "utc-campus-local-v2" if args.map_id=="utc-campus" and getattr(args,"campus_policy_version","v1")=="v2" else None
        )
        events = dict(training_events(env.config)) if getattr(args,"dynamic_training",True) else {}
        while env.status not in ("completed", "failed", "truncated"):
            if env.time in events:
                env.add_event(events[env.time])
            observation = env.prepare()
            actions = env.heuristic()
            obs, masks, neighbors = tensors(observation)
            active = masks.sum(-1) > 1
            if active.any():
                batches.append((obs, masks, neighbors, torch.tensor([actions]), active))
                decisions += int(active.sum())
            env.step(actions)
            steps += 1
        print(f"Expert episode {episode+1}/{episodes}: {env.status}, delivered={env.metrics()['delivered']}/{len(env.orders)}",flush=True)
    if not batches:
        raise ValueError("No expert decisions available for warm start")
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    rng = random.Random(args.seed)
    losses = []
    model.train()
    for epoch in range(epochs):
        rng.shuffle(batches)
        for begin in range(0, len(batches), 64):
            values = [
                torch.cat([b[i] for b in batches[begin : begin + 64]]).to(args.device)
                for i in range(5)
            ]
            obs, masks, neighbors, actions, active = values
            distribution, _ = model(obs, masks, neighbors)
            loss = -distribution.log_prob(actions)[active].mean()
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 0.5)
            optimizer.step()
            losses.append(float(loss.detach()))
    return dict(
        method="heuristic-behavior-cloning",
        episodes=episodes,
        epochs=epochs,
        env_steps=steps,
        decision_samples=decisions,
        seconds=time.perf_counter() - started,
        final_loss=losses[-1],
        seed_base=7000000 + args.seed * 10000,
    )
