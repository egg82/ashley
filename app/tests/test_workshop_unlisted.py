"""An unlisted bench (a chat's own, `benches.listed = false`) stays out of its owner's open and closed bench lists and
out of their bench search, it and its pieces, while a listed one beside it is found."""

from ashley.workshop.model import Owner
from contract.conversations_support import aexecute, db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run
from test_workshop_postgres import add, workshop_on


def test_an_unlisted_bench_is_in_no_list_and_no_search(db_url: str) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home))

    async def scenario() -> None:
        async with workshop_on(db_url) as shop:
            shown = await shop.open(alana, "lighthouse")
            hidden = await shop.open(alana, "attic")
            await shop.apply(alana, shown.id, add(alana, "lighthouse"))
            await shop.apply(alana, hidden.id, add(alana, "lighthouse"))
            assert {m.bench_id for m in await shop.search(alana, "lighthouse", 10)} == {shown.id, hidden.id}
            await aexecute(db_url, "UPDATE benches SET listed = false WHERE id = %s", (hidden.id,))
            assert [b.id for b in await shop.open_benches(alana)] == [shown.id]
            assert {m.bench_id for m in await shop.search(alana, "lighthouse", 10)} == {shown.id}
            await shop.close(alana, shown.id)
            await shop.close(alana, hidden.id)
            assert [b.id for b in await shop.closed_benches(alana)] == [shown.id]

    run(scenario())


def test_a_bench_opened_unlisted_is_read_by_its_id_and_in_no_list(db_url: str) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home))

    async def scenario() -> None:
        async with workshop_on(db_url) as shop:
            shown = await shop.open(alana, "lighthouse")
            hidden = await shop.open(alana, "attic", listed=False)
            assert [b.id for b in await shop.open_benches(alana)] == [shown.id]
            assert (await shop.read(alana, hidden.id)).bench.title == "attic"

    run(scenario())
