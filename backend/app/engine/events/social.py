"""Events between two tributes: alliance offers and encounters."""

from app.engine.context import TurnContext
from app.engine.events.base import ChoiceEvent, ChoiceSpec, Option
from app.engine.items import best_weapon, pretty
from app.models import Participant


def _free_others(ctx: TurnContext, p: Participant, *, allow_allies: bool) -> list[Participant]:
    return [q for q in ctx.alive()
            if q is not p and q.id not in ctx.busy and (allow_allies or not ctx.allied(p, q))]


class AllianceOffer(ChoiceEvent):
    key = "alliance_offer"
    phases = ("day",)

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 2.0 if len(ctx.alive()) > 3 else 0.0

    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec | None:
        candidates = _free_others(ctx, p, allow_allies=False)
        if not candidates:
            return None
        q = ctx.rng.choice(candidates)
        weapon = best_weapon(q.inventory)
        armed = f", a {pretty(weapon)} in hand" if weapon else ""
        options = [
            Option("accept", f"Team up with {ctx.n(q)}"),
            Option("decline", "Refuse and go your own way"),
        ]
        if best_weapon(p.inventory):
            options.append(Option("ambush", f"Pretend to agree, then attack {ctx.n(q)}"))
        return ChoiceSpec(
            prompt=f"{ctx.n(p)}, {ctx.n(q)} approaches you{armed}. \"We'd last longer together,\" they say. Will you team up?",
            options=options,
            context={"other_id": q.id},
            involved=[q],
        )

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        q = ctx.get(context["other_id"])
        if q is None or not q.alive:
            return f"By the time {ctx.n(p)} decides, the other tribute is gone."
        if option == "accept":
            target = q.alliance_id or p.alliance_id or ctx.next_alliance_id()
            old = p.alliance_id
            for member in ctx.game.participants:  # merge p's old alliance into the new one
                if old is not None and member.alliance_id == old:
                    member.alliance_id = target
            p.alliance_id = q.alliance_id = target
            return f"{ctx.n(p)} and {ctx.n(q)} shake hands and form an alliance."
        if option == "ambush":
            return f"{ctx.n(p)} fakes a smile and strikes. " + ctx.fight(p, q, attacker_bonus=4)
        return f"{ctx.n(p)} turns {ctx.n(q)} down. They part ways warily."


class Encounter(ChoiceEvent):
    key = "encounter"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        alive = len(ctx.alive())
        return 1.5 + 6 / max(alive, 1)  # more likely as the field shrinks

    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec | None:
        candidates = _free_others(ctx, p, allow_allies=False)
        betrayal = False
        if not candidates:
            # Only allies left. The alliance can't last forever.
            candidates = _free_others(ctx, p, allow_allies=True)
            betrayal = bool(candidates)
        if not candidates:
            return None
        q = ctx.rng.choice(candidates)
        weapon = best_weapon(q.inventory)
        armed = f" They're carrying a {pretty(weapon)}." if weapon else ""
        if betrayal:
            prompt = (f"{ctx.n(p)}, only your alliance is left. {ctx.n(q)} is asleep a few steps away.{armed} "
                      "There can only be one victor.")
        else:
            prompt = f"{ctx.n(p)}, you stumble upon {ctx.n(q)} by a fallen tree. They haven't seen you yet.{armed}"
        return ChoiceSpec(
            prompt=prompt,
            options=[
                Option("attack", f"Attack {ctx.n(q)}"),
                Option("sneak_away", "Slip away quietly"),
                Option("call_truce", "Step out and propose a truce"),
            ],
            context={"other_id": q.id, "betrayal": betrayal},
            involved=[q],
        )

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        q = ctx.get(context["other_id"])
        if q is None or not q.alive:
            return f"{ctx.n(p)} looks again, but the other tribute is gone."
        if option == "attack":
            if context.get("betrayal"):
                p.alliance_id = None
            return f"{ctx.n(p)} attacks first. " + ctx.fight(p, q, attacker_bonus=3)
        if option == "sneak_away":
            if ctx.check(p, "stealth", 13, ("camouflage",)):
                return f"{ctx.n(p)} slips away before {ctx.n(q)} notices."
            return f"A branch snaps. {ctx.n(q)} spots {ctx.n(p)}. " + ctx.fight(q, p)
        # call_truce
        if ctx.check(p, "charisma", 15, ("persuasion",)):
            return f"{ctx.n(p)} talks {ctx.n(q)} down. They agree to leave each other alone, for now."
        return f"{ctx.n(q)} doesn't trust {ctx.n(p)}. " + ctx.fight(q, p)
