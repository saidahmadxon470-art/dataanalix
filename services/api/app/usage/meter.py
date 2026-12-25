"""Reserve before the work, settle with what happened, release if it never started.

The database does the arithmetic and holds the lock (`usage_reserve`, `usage_settle`,
`usage_release`), so two requests can never both take the last unit of a limit. This module only
asks, and turns a refusal into the error the user sees. A record never contains prompts, answers
or rows: only what kind of work it was, how much, and how it ended.
"""

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.db.database import Database
from app.errors import AILimitReached, LimitReached
from app.models import Principal

logger = logging.getLogger("dataanalix.usage")

AI = "ai_completion"
ANALYSIS = "analysis_run"
REPORT = "report"
UPLOAD = "dataset_upload"


@dataclass(frozen=True)
class Reservation:
    event_id: UUID
    event_type: str


@dataclass(frozen=True)
class Cost:
    """What a provider said a call used. Anything it did not say stays None, never a guess."""

    provider: str
    model: str
    input_tokens: int | None
    output_tokens: int | None


def price_micros(input_tokens: int, output_tokens: int, input_price: int, output_price: int) -> int:
    """Cost in millionths of the currency unit, from prices per million tokens (rounded)."""
    return (input_tokens * input_price + output_tokens * output_price + 500_000) // 1_000_000


class Meter:
    def __init__(self, database: Database, *, ai_global_daily: int | None = None):
        self._database = database
        self._ai_global_daily = ai_global_daily

    def reserve(
        self,
        principal: Principal,
        event_type: str,
        *,
        quantity: int = 0,
        workspace_id: UUID | None = None,
        metadata: dict | None = None,
    ) -> Reservation:
        """Takes one unit of every limit of this kind of work, or raises LimitReached."""
        with self._database.session(principal) as db, db.writer():
            row = db.one(
                "select * from public.usage_reserve(:kind, :quantity, :workspace,"
                " cast(:metadata as jsonb), :global_limit)",
                kind=event_type,
                quantity=quantity,
                workspace=workspace_id,
                metadata=json.dumps(metadata or {}),
                global_limit=self._ai_global_daily if event_type == AI else None,
            )
        if row["allowed"]:
            return Reservation(row["event_id"], event_type)
        refused = AILimitReached if event_type == AI else LimitReached
        raise refused(
            row["hit_metric"],
            row["hit_period"],
            row["hit_used"],
            row["hit_limit"],
            row["hit_resets_at"],
        )

    def settle(
        self,
        reservation: Reservation,
        principal: Principal,
        *,
        quantity: int | None = None,
        metadata: dict | None = None,
        cost: Cost | None = None,
        request_id: str | None = None,
    ) -> bool:
        """Records how it ended. Losing the record must not hide work that was already done."""
        try:
            with self._database.session(principal) as db, db.writer():
                micros, basis = self._cost(db, cost)
                row = db.one(
                    "select public.usage_settle(:event, :quantity, cast(:metadata as jsonb),"
                    " :micros, :basis, :request) as done",
                    event=reservation.event_id,
                    quantity=quantity,
                    metadata=json.dumps(metadata or {}),
                    micros=micros,
                    basis=basis,
                    request=(request_id or None) and request_id[:200],
                )
            return bool(row["done"])
        except Exception as exc:
            logger.error("Could not settle usage: %s", type(exc).__name__)
            return False

    def release(
        self,
        reservation: Reservation,
        principal: Principal,
        *,
        reason: str,
        metadata: dict | None = None,
    ) -> bool:
        """The work never really started, so it does not count."""
        try:
            with self._database.session(principal) as db, db.writer():
                row = db.one(
                    "select public.usage_release(:event, cast(:metadata as jsonb)) as done",
                    event=reservation.event_id,
                    metadata=json.dumps((metadata or {}) | {"released_because": reason[:100]}),
                )
            return bool(row["done"])
        except Exception as exc:
            logger.error("Could not release usage: %s", type(exc).__name__)
            return False

    @staticmethod
    def _cost(db, cost: Cost | None) -> tuple[int | None, str | None]:
        """An estimate from the provider's token counts and the configured price, else unknown."""
        if cost is None:
            return None, None
        if cost.input_tokens is None or cost.output_tokens is None:
            return None, "unknown"  # the provider did not say what it used
        price = db.one(
            "select input_micros_per_mtok as i, output_micros_per_mtok as o"
            " from public.model_prices where provider = :provider"
            # The model's exact name, or its name without a dated snapshot suffix. Never a prefix:
            # "gpt-4.1-mini" must not be priced as "gpt-4.1".
            " and (model = :model or model = regexp_replace(:model,"
            " '-[0-9]{4}-[0-9]{2}-[0-9]{2}$', '')) and effective_from <= now()"
            " order by effective_from desc limit 1",
            provider=cost.provider,
            model=cost.model,
        )
        if price is None:
            return None, "unknown"  # no price configured for this model
        return price_micros(cost.input_tokens, cost.output_tokens, price["i"], price["o"]), (
            "estimated"
        )

    @contextmanager
    def charge(
        self,
        principal: Principal,
        event_type: str,
        *,
        quantity: int = 0,
        workspace_id: UUID | None = None,
        metadata: dict | None = None,
    ) -> Iterator["Charge"]:
        """Counts the work inside the block: settled when it ends, released if it raises."""
        reservation = self.reserve(
            principal, event_type, quantity=quantity, workspace_id=workspace_id, metadata=metadata
        )
        held = Charge(self, principal, reservation)
        try:
            yield held
        except BaseException:
            held.release("failed before finishing")
            raise
        held.settle()

    def require_room(self, principal: Principal, needs: dict[str, int]) -> None:
        """Refuses work that no limit would allow now, before anyone waits for it.

        `needs` says how much the work takes of which limits. It counts nothing: `charge` does.
        """
        for item in self.overview(principal)["limits"]:
            need, limit = needs.get(item["metric"]), item["limit"]
            if need is None or limit is None or (item["used"] or 0) + need <= limit:
                continue
            used = need if item["used"] is None else item["used"]  # None: a limit on each piece
            resets_at = item["resets_at"] and datetime.fromisoformat(item["resets_at"])
            raise LimitReached(item["metric"], item["period"], used, limit, resets_at)

    def overview(self, principal: Principal, user_id: UUID | None = None) -> dict:
        with self._database.session(principal) as db:
            row = db.one("select public.usage_overview(cast(:user as uuid)) as o", user=user_id)
        return row["o"]


class Charge:
    """One counted piece of work. It ends exactly once: settled, or released."""

    def __init__(self, meter: Meter, principal: Principal, reservation: Reservation):
        self._meter, self._principal, self.reservation = meter, principal, reservation
        self.quantity: int | None = None
        self.metadata: dict = {}
        self._done = False

    def release(self, reason: str) -> None:
        if not self._done:
            self._done = True
            self._meter.release(self.reservation, self._principal, reason=reason)

    def settle(self) -> None:
        if not self._done:
            self._done = True
            self._meter.settle(
                self.reservation, self._principal, quantity=self.quantity, metadata=self.metadata
            )
