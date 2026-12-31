"""Events between two tributes: alliance offers and encounters."""

from app.engine.context import TurnContext
from app.engine.events.base import ChoiceEvent, ChoiceSpec, Option
from app.engine.items import best_weapon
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
        armed = ctx.t("ally.armed", weapon=ctx.item(weapon)) if weapon else ""
        options = [
            Option("accept", ctx.t("ally.accept", other=ctx.n(q))),
            Option("decline", ctx.t("ally.decline")),
        ]
        if best_weapon(p.inventory):
            options.append(Option("ambush", ctx.t("ally.ambush", other=ctx.n(q))))
        return ChoiceSpec(
            prompt=ctx.t("ally.prompt", name=ctx.n(p), other=ctx.n(q), armed=armed),
            options=options,
            context={"other_id": q.id},
            involved=[q],
        )

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        q = ctx.get(context["other_id"])
        if q is None or not q.alive:
            return ctx.t("ally.gone", name=ctx.n(p))
        if option == "accept":
            target = q.alliance_id or p.alliance_id or ctx.next_alliance_id()
            old = p.alliance_id
            for member in ctx.game.participants:  # merge p's old alliance into the new one
                if old is not None and member.alliance_id == old:
                    member.alliance_id = target
            p.alliance_id = q.alliance_id = target
            return ctx.t("ally.formed", name=ctx.n(p), other=ctx.n(q))
        if option == "ambush":
            return ctx.t("ally.ambushed", name=ctx.n(p)) + ctx.fight(p, q, attacker_bonus=4)
        return ctx.t("ally.declined", name=ctx.n(p), other=ctx.n(q))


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
        armed = ctx.t("enc.armed", weapon=ctx.item(weapon)) if weapon else ""
        key = "enc.betrayal" if betrayal else "enc.prompt"
        return ChoiceSpec(
            prompt=ctx.t(key, name=ctx.n(p), other=ctx.n(q), armed=armed),
            options=[
                Option("attack", ctx.t("enc.attack", other=ctx.n(q))),
                Option("sneak_away", ctx.t("enc.sneak")),
                Option("call_truce", ctx.t("enc.truce")),
            ],
            context={"other_id": q.id, "betrayal": betrayal},
            involved=[q],
        )

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        q = ctx.get(context["other_id"])
        if q is None or not q.alive:
            return ctx.t("enc.gone", name=ctx.n(p))
        if option == "attack":
            if context.get("betrayal"):
                p.alliance_id = None
            return ctx.t("enc.attacks", name=ctx.n(p)) + ctx.fight(p, q, attacker_bonus=3)
        if option == "sneak_away":
            if ctx.check(p, "stealth", 13, ("camouflage",)):
                return ctx.t("enc.slipped", name=ctx.n(p), other=ctx.n(q))
            return ctx.t("enc.spotted", name=ctx.n(p), other=ctx.n(q)) + ctx.fight(q, p)
        # call_truce
        if ctx.check(p, "charisma", 15, ("persuasion",)):
            return ctx.t("enc.truced", name=ctx.n(p), other=ctx.n(q))
        return ctx.t("enc.distrust", name=ctx.n(p), other=ctx.n(q)) + ctx.fight(q, p)
