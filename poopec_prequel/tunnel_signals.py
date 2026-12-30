from dataclasses import dataclass


@dataclass(frozen=True)
class TunnelDecision:
    direction: int
    votes: int

