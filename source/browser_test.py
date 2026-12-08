"""Exercise the standalone companion with real Chromium controls and networking disabled."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

KEY = "dominant-species-solo-v1"
ROWS = ["adaptation", "abundance", "wanderlust"]
ELEMENTS = ["meat", "sun", "seed", "water", "grub", "grass"]
CARDS = ["Aquatic", "Biodiversity", "Biomass", "Blight", "Catastrophe"]


def saved(page):
    return json.loads(page.evaluate("(key) => localStorage.getItem(key)", KEY))


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def add_disk(page, row, element):
    return button(page, f"Add {element.title()} to {row.title()}")


def exercise(browser, uri):
    context = browser.new_context(
        viewport={"width": 390, "height": 850}, is_mobile=True, has_touch=True, offline=True,
        accept_downloads=True,
    )
    page = context.new_page()
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: network.append(req.url) if req.url.startswith(("http:", "https:")) else None)
    page.goto(uri)
    page.locator("form[data-form=start] button[type=submit]").click()
    expect(page.locator("#turn-focus")).to_have_text("Enter board draws")
    expect(page.locator("#version")).to_have_text("v1.0.2")
    expect(page.locator(".score-strip")).to_contain_text("45 in pool")
    page.locator('[name="card-0"]').select_option(CARDS[0])
    for element in ["water", "meat", "seed", "grass"]:
        add_disk(page, "adaptation", element).click()
    expect(add_disk(page, "adaptation", "grub")).to_be_disabled()
    button(page, "Remove Meat from Adaptation slot 2").click()
    add_disk(page, "adaptation", "sun").click()
    assert saved(page)["supply"]["supplyDraws"]["adaptation"] == ["water", "sun", "seed", "grass"]
    page.reload()
    expect(button(page, "Remove Sun from Adaptation slot 2")).to_be_visible()
    expect(page.locator('[name="card-0"]')).to_have_value(CARDS[0])
    button(page, "Game menu").click()
    with page.expect_download() as downloaded:
        button(page, "Export save").click()
    export = Path(downloaded.value.path()).read_bytes()
    assert json.loads(export)["supply"]["supplyDraws"]["adaptation"] == ["water", "sun", "seed", "grass"]
    page.locator("#import-file").set_input_files({"name": "save.json", "mimeType": "application/json", "buffer": export})
    expect(button(page, "Remove Sun from Adaptation slot 2")).to_be_visible()

    for row in ROWS[1:]:
        for element in ELEMENTS[:4]:
            add_disk(page, row, element).click()
    for i, terrain in enumerate(["sea", "wetland", "forest"]):
        page.locator(f'[name="stack-{i}"]').select_option(terrain)
    for i, card in enumerate(CARDS):
        page.locator(f'[name="card-{i}"]').select_option(card)
    button(page, "Begin Planning").click()
    assert saved(page)["game"]["boxes"]["adaptation"] == ["water", "sun", "seed", "grass"]
    before = saved(page)
    page.locator('[data-do="draw"]').click()
    first = page.locator(".current-card").inner_text()
    assert saved(page) == before
    page.reload()
    page.locator('[data-do="draw"]').click()
    assert page.locator(".current-card").inner_text() == first
    button(page, "Pawn placed · Continue").click()
    assert len(saved(page)["game"]["pawns"]) == 1
    button(page, "Undo").click()
    assert saved(page) == before
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")

    old = json.loads(export)
    old.pop("supply")
    old["game"]["version"] = "0.2.0"
    page.locator("#import-file").set_input_files({
        "name": "v0.2.0.json", "mimeType": "application/json", "buffer": json.dumps(old).encode(),
    })
    expect(page.locator("#turn-focus")).to_have_text("Enter board draws")
    assert saved(page)["game"]["version"] == "1.0.2"
    assert saved(page)["game"]["animals"]["amphibians"]["pool"] == 45
    assert not errors and not network, (errors, network)
    context.close()
    print(f"PASS Chromium {browser.version} at 390px · offline tap entry, middle-slot correction, reload, export/import, bot reveal, Undo and v0.2 import")


def exercise_earth_preview(browser, uri):
    """Reconstruct the affected tiles from the Turn 5 Competition report."""
    context = browser.new_context(viewport={"width": 390, "height": 850}, is_mobile=True, has_touch=True, offline=True)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(uri)
    page.evaluate("""() => {
      game = newGame('birds',['amphibians','reptiles','mammals'],true,3829362152);
      game.turn = 5; game.phase = 'execution';
      for (const tile of Object.values(game.tiles)) for (const id of game.ids) tile.cubes[id] = 0;
      const positions = {B1:['wetland',4,4,0,3], B2:['desert',2,0,1,0], D4:['tundra',3,0,0,1]};
      for (const [name,[terrain,...counts]] of Object.entries(positions)) {
        if (!game.tiles[name]) game.stacks[0].left--;
        game.tiles[name] = {terrain,cubes:Object.fromEntries(game.ids.map((id,i)=>[id,counts[i]]))};
      }
      game.corners = {};
      for (const [name,elements] of Object.entries({
        B1:['water','seed','meat','meat',null,null],
        B2:['seed','seed',null,'seed','meat','seed'],
        D4:['meat',null,'water','seed','meat','water']
      })) elements.forEach((el,i)=>{ if (el) game.corners[VERTICES_OF[name][i]]=el; });
      const additions={mammals:['water'],reptiles:['water','sun','grub'],birds:['water','seed'],amphibians:['sun','seed','grass']};
      for (const id of game.ids) {
        game.animals[id].added=additions[id];
        game.animals[id].pool=44-sum(occupied(game,id).map(n=>game.tiles[n].cubes[id]));
      }
      game.pawns={'competition-1':{actor:'mammals',card:4,focus:'pressure'}};
      game.cursor=EXECUTION.indexOf('competition-1');
      validateState(game); save(); render();
    }""")
    before = saved(page)
    page.evaluate("""() => {
      const hits=[{tile:'D4',victim:'amphibians'},{tile:'B1',victim:'reptiles'},{tile:'B2',victim:'birds'}];
      showChoicePreview(nextStep(game), {hits,label:hitLabel(game,hits)});
    }""")
    expect(page.locator(".map-preview-status")).to_contain_text("Projected board")
    expect(page.locator(".hex[data-tile=B2]")).to_have_attribute("aria-label", "B2 Desert · Mammals 2 · Mammals dominant · changes in pending action")
    expect(page.locator(".hex[data-tile=D4]")).to_have_attribute("aria-label", "D4 Tundra · Mammals 3 · Mammals dominant · changes in pending action")
    page.locator(".hex[data-tile=B1]").click()
    expect(page.locator(".tile-detail")).to_contain_text("Reptiles 3 cubes")
    expect(page.locator(".map-cube-changes")).to_have_text("Cube changes · Reptiles 4 → 3")
    button(page, "Before action").click()
    expect(page.locator(".hex[data-tile=B2]")).to_have_attribute("aria-label", "B2 Desert · Mammals 2, Birds 1 · Birds dominant · changes in pending action")
    expect(page.locator(".tile-detail")).to_contain_text("Reptiles 4 cubes")
    assert saved(page) == before
    button(page, "After action").click()
    button(page, "Undo").click()
    expect(page.locator(".map-preview-status")).to_contain_text("confirmed actions")
    assert saved(page) == before
    page.evaluate("""() => {
      const hits=[{tile:'D4',victim:'amphibians'},{tile:'B1',victim:'reptiles'},{tile:'B2',victim:'birds'}];
      showChoicePreview(nextStep(game), {hits,label:hitLabel(game,hits)});
    }""")
    button(page, "Applied · Continue").click()
    expect(page.locator(".map-preview-status")).to_contain_text("confirmed actions")
    assert saved(page)["game"]["tiles"]["B1"]["cubes"]["reptiles"] == 3
    button(page, "Undo").click()
    assert saved(page) == before
    # Set up the same three Reptiles after Blight removes their last matching element.
    page.evaluate("""() => {
      game.pawns={}; game.cursor=EXECUTION.length;
      game.tiles.B1.cubes.reptiles=3; game.animals.reptiles.pool++;
      delete game.corners[VERTICES_OF.B1[0]];
      delete game.corners[VERTICES_OF.B1[1]];
      validateState(game); save(); render();
    }""")
    before_extinction = saved(page)
    button(page, "Show Mammals move").click()
    expect(page.locator(".loss-checklist")).to_contain_text("Reptiles −3 (3 → 0)")
    expect(page.locator(".hex[data-tile=B1]")).to_have_class("hex preview-changed preview-loss")
    page.locator(".loss-checklist button[data-tile=B1]").first.click()
    expect(page.locator(".map-cube-changes")).to_contain_text("Reptiles 3 → 0")
    button(page, "Before action").click()
    expect(page.locator(".tile-detail")).to_contain_text("Reptiles 3 cubes / 0 matches")
    assert saved(page) == before_extinction
    button(page, "After action").click()
    button(page, "Applied · Continue").click()
    assert saved(page)["game"]["tiles"]["B1"]["cubes"]["reptiles"] == 0
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert not errors, errors
    context.close()
    print("PASS Turn 5 Competition map preview, toggling and cancelling, Apply/Undo, Extinction tile checklist")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", type=Path, default=Path(__file__).resolve().parent.parent / "Dominant_Species_Solo.html")
    parser.add_argument("--chromium")
    parser.add_argument("--headless-shell", action="store_true")
    args = parser.parse_args()
    flags = ["--no-sandbox"]
    if args.headless_shell:
        flags.extend(["--no-zygote", "--single-process", "--disable-gpu", "--disable-dev-shm-usage"])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, args=flags)
        try:
            exercise(browser, args.html.resolve().as_uri())
            exercise_earth_preview(browser, args.html.resolve().as_uri())
        finally:
            browser.close()


if __name__ == "__main__":
    main()
