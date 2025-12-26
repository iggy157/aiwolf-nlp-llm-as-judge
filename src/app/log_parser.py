"""
Parser for werewolf game log files.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass
class LogEntry:
    """Represents a single log entry from the werewolf game.

    Column structure varies by message_type:
    - status: day, "status", agent_idx, role, alive/dead, original_name, game_name
    - talk: day, "talk", talk_idx, turn, agent_idx, text
    - whisper: day, "whisper", whisper_idx, turn, agent_idx, text
    - divine: day, "divine", seer_agent_idx, target_agent_idx, result
    - vote: day, "vote", voter_agent_idx, target_agent_idx
    - execute: day, "execute", executed_agent_idx, role
    - guard: day, "guard", knight_agent_idx, target_agent_idx, target_role
    - attackVote: day, "attackVote", voter_agent_idx, target_agent_idx
    - attack: day, "attack", attacked_agent_idx, success_flag
    """

    day: int
    message_type: str
    # For talk/whisper
    talk_idx: int = 0
    turn: int = 0
    speaker_id: int = 0
    content: str = ""
    # For status
    role: str = ""
    status: str = ""
    # For vote/divine/guard/attack
    agent_idx: int = 0
    target_idx: int = 0
    result: str = ""

    @property
    def is_talk(self) -> bool:
        return self.message_type == "talk"

    @property
    def is_whisper(self) -> bool:
        return self.message_type == "whisper"

    @property
    def is_status(self) -> bool:
        return self.message_type == "status"

    @property
    def is_vote(self) -> bool:
        return self.message_type == "vote"

    @property
    def is_divine(self) -> bool:
        return self.message_type == "divine"

    @property
    def is_execute(self) -> bool:
        return self.message_type == "execute"

    @property
    def is_guard(self) -> bool:
        return self.message_type == "guard"

    @property
    def is_attack(self) -> bool:
        return self.message_type in ("attack", "attackVote")


@dataclass
class PlayerInfo:
    """Information about a player."""

    player_id: int
    role: str
    status: str
    agent_name: str
    character_name: str


class WerewolfLogParser:
    """Parser for werewolf game log files."""

    def __init__(self, log_path: str | Path):
        self.log_path = Path(log_path)
        self.entries: list[LogEntry] = []
        self.players: dict[int, PlayerInfo] = {}
        self._parse()

    def _parse(self) -> None:
        """Parse the log file."""
        with open(self.log_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 3:
                    continue

                day = int(row[0])
                message_type = row[1]

                if message_type == "status" and len(row) >= 7:
                    # status: day, "status", agent_idx, role, alive/dead, original_name, game_name
                    entry = LogEntry(
                        day=day,
                        message_type=message_type,
                        agent_idx=int(row[2]),
                        role=row[3],
                        status=row[4],
                    )
                    self.entries.append(entry)
                    self.players[entry.agent_idx] = PlayerInfo(
                        player_id=entry.agent_idx,
                        role=entry.role,
                        status=entry.status,
                        agent_name=row[5],
                        character_name=row[6],
                    )

                elif message_type in ("talk", "whisper") and len(row) >= 6:
                    # talk/whisper: day, type, talk_idx, turn, agent_idx, text
                    entry = LogEntry(
                        day=day,
                        message_type=message_type,
                        talk_idx=int(row[2]),
                        turn=int(row[3]),
                        speaker_id=int(row[4]),
                        content=row[5],
                    )
                    self.entries.append(entry)

                elif message_type == "divine" and len(row) >= 5:
                    # divine: day, "divine", seer_agent_idx, target_agent_idx, result
                    entry = LogEntry(
                        day=day,
                        message_type=message_type,
                        agent_idx=int(row[2]),
                        target_idx=int(row[3]),
                        result=row[4],
                    )
                    self.entries.append(entry)

                elif message_type in ("vote", "attackVote") and len(row) >= 4:
                    # vote/attackVote: day, type, voter_agent_idx, target_agent_idx
                    entry = LogEntry(
                        day=day,
                        message_type=message_type,
                        agent_idx=int(row[2]),
                        target_idx=int(row[3]),
                    )
                    self.entries.append(entry)

                elif message_type == "execute" and len(row) >= 4:
                    # execute: day, "execute", executed_agent_idx, role
                    entry = LogEntry(
                        day=day,
                        message_type=message_type,
                        agent_idx=int(row[2]),
                        role=row[3],
                    )
                    self.entries.append(entry)

                elif message_type == "guard" and len(row) >= 5:
                    # guard: day, "guard", knight_agent_idx, target_agent_idx, target_role
                    entry = LogEntry(
                        day=day,
                        message_type=message_type,
                        agent_idx=int(row[2]),
                        target_idx=int(row[3]),
                        role=row[4],
                    )
                    self.entries.append(entry)

                elif message_type == "attack" and len(row) >= 4:
                    # attack: day, "attack", attacked_agent_idx, success_flag
                    entry = LogEntry(
                        day=day,
                        message_type=message_type,
                        agent_idx=int(row[2]),
                        result=row[3],
                    )
                    self.entries.append(entry)

    def get_talks(self) -> list[LogEntry]:
        """Get all talk entries."""
        return [e for e in self.entries if e.is_talk]

    def get_talks_by_day(self, day: int) -> list[LogEntry]:
        """Get talk entries for a specific day."""
        return [e for e in self.entries if e.is_talk and e.day == day]

    def get_talks_by_player(self, player_id: int) -> list[LogEntry]:
        """Get talk entries for a specific player."""
        return [e for e in self.entries if e.is_talk and e.speaker_id == player_id]

    def get_days(self) -> list[int]:
        """Get all unique days in the log."""
        return sorted(set(e.day for e in self.entries))

    def get_conversation_text(self) -> str:
        """Get the full conversation as formatted text."""
        lines = []
        current_day = -1

        for entry in self.entries:
            if entry.is_talk:
                if entry.day != current_day:
                    current_day = entry.day
                    lines.append(f"\n=== Day {current_day} ===\n")

                speaker = self.players.get(entry.speaker_id)
                speaker_name = (
                    speaker.character_name if speaker else f"Player{entry.speaker_id}"
                )
                lines.append(f"[{speaker_name}]: {entry.content}")

        return "\n".join(lines)

    def get_player_name(self, player_id: int) -> str:
        """Get the character name for a player ID."""
        player = self.players.get(player_id)
        return player.character_name if player else f"Player{player_id}"

    def get_game_summary(self) -> dict:
        """Get a summary of the game."""
        talks = self.get_talks()
        return {
            "total_days": len(self.get_days()),
            "total_talks": len(talks),
            "players": {
                pid: {
                    "name": p.character_name,
                    "role": p.role,
                    "talk_count": len(self.get_talks_by_player(pid)),
                }
                for pid, p in self.players.items()
            },
        }
