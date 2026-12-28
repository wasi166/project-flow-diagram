---
name: project-flow-diagram
description: Use when the user asks to diagram, visualize, map or explain how a software project is set up, or how a feature flows through the code (architecture diagram, code path, request flow, data flow, "show me where the code goes"), or what its data models, database entities and their relations are (data model, schema or entity-relation diagram). Reads the repo and produces one HTML page with three tabs: an architecture figure, one separate figure per flow, and the data stores plus one entity-relation figure per domain. Every block names its source file and function.
---

# Project flow diagram

Produces a single self-contained HTML page (inline SVG, light and dark) from the actual code:

1. **Architecture figure**: the layers (client, CLI, API, modules, data stores, models, external services) and which calls which.
2. **One figure per flow**, kept separate, never merged into the architecture figure. A flow is one path through the code: a user action, a request, a job, a pipeline.
3. **A data-models tab** (when the project stores data): where the data lives (offline database, server database, key stores), then one figure per domain showing the entities, their key fields and the relations between them.
4. **Every block carries file names** (`path/file.ext: function()`), so the reader can open the code at each hop.

The page has one tab per group (Architecture, Flows, Data models). Each figure sits in its own card, with a jump bar at the top of its tab, so a reader can go straight to one flow or one data model. The renderer does the layout: layer bands, right-angle arrows that never cross a block, numbered steps. You write the spec; do not hand-draw SVG.

## Rules

- Evidence only. Every file and function in a block must be one you opened or grepped. Never write a name from memory or from the README alone. If you cannot find the code for a hop, leave the block out or mark its `note` "not found in code".
- Separate flows. Pick the flows that matter, usually 2 to 5: each way data enters (upload, import, webhook, cron), each way it is read (search, query, report), auth, background jobs, build/deploy if non-trivial. One flow per figure, each with its own heading and caption.
- Name the entry and the exit. A flow starts where the trigger lives (UI handler, route, CLI command, scheduler) and ends where the result lands (DB write, response, file, UI render).
- File paths are relative to the repo root; put the symbol after a colon. Show an HTTP route as `METHOD /path` beside its handler. Keep one or two files per block; split the block if it needs more.
- Parallel work (two queries at once, fan-out) goes in a nested list inside `steps`; it is drawn as a dashed "in parallel" frame and re-converges at the next step.
- Short blocks: title is 1 to 5 words, `note` only for what the file name cannot say (e.g. "top 30", "optional").
- Do not invent flows to fill space. A small project gets the architecture figure plus one or two flows.

## Drawing the architecture figure well

The architecture figure is the first thing the reader sees. It answers one question: *which part calls which, and where do the boundaries sit?* Keep it that readable:

- **Layers, named.** Give `architecture.layers` one name per row (`"Entry points"`, `"HTTP API"`, `"Modules"`, `"Storage and models"`). Each row is drawn as a labelled band. Use 3 to 5 layers.
- **At most 3 or 4 blocks per row**, one block per module or service, not per file. Put file names inside the block; do not give every file its own box.
- **Order the rows by call direction**: callers on top, what they depend on below. Order the blocks within a row so that the arrows run straight down where possible (a block should sit above the thing it calls most).
- **Label every arrow** with what travels or what is called (`POST /ask/stream`, `SQL`, `embed, rerank`). An unlabelled arrow only says "related".
- **Dashed arrows (`"dashed": true`) for indirect or optional links**, such as "reaches the database only through `store.ingest()`". Everything else is solid.
- **Keep it to about 10 edges.** If a diagram needs more, you are drawing a flow; move it to a flow figure. A skip-layer arrow (UI straight to the modules, around the API) is fine, and the renderer routes it down the side.
- **Leave the paths out.** The architecture shows who may call whom; the order of the calls belongs in a flow.
- **The caption states the claim** the figure proves (for example: "only `rag/store.py` touches Postgres, and only `rag/llm.py` talks to Claude"), not "an overview of the system".

## Drawing each flow well

- One flow = one figure = one trigger. The numbered badges give the reading order; the heading names the trigger and the result ("Ask: a question becomes a streamed answer").
- `per_row`: 3 when blocks carry two files or long paths, 4 only for short blocks. A flow of 4 to 9 steps reads best.
- Say what is different about the figure in the caption (the guarantee, the cost, the failure path), not what the heading already says.
- The label before the colon in the heading (`Ingest: ...`) becomes the jump-bar button, so keep it to one or two words.

## Drawing the data models well

The data tab answers three questions: *where does the data live, which entities matter most, and how are they related?*

- **Start with the stores figure** (`data.stores`, same shape as the architecture). One block per place data is kept: the offline or on-device database, the server database, key or secret stores, caches, files. Use layers such as "App code", "On this device (offline)", "Server". Set `"main": true` on the primary database.
- **If a store's schema is not in the repo, say so.** A mobile or front-end repo usually sees the server database only as API payloads. Draw the block, write "schema not in this repo" in its `note`, name the payload files, and use a dashed edge. Do not draw server tables you cannot see.
- **One figure per domain, not one giant diagram.** At most about 10 entities per figure and 3 per row. Group by what belongs together (orders, users, billing); an entity may appear in two figures when it joins them.
- **Name the store on every model figure** with `"store": "Offline database (Core Data)"`; it is shown above the heading, so the reader always knows which database the entities are in.
- **Mark the main entities** with `"main": true`: the one or two per figure that the rest hang off. They get a heavier border and a MAIN tag. If everything is main, nothing is.
- **Key fields only**: ids, foreign keys, sync or status flags, and the fields that hold the actual payload. Four to eight per entity, written `name: Type` exactly as the schema declares them. Never list all thirty columns.
- **Rows run parent to child**: owners on top, what they own below, lookups and standalone entities in the last row. Name the rows with `layers`.
- **Relations come from the schema, never from similar field names.** Read the schema file (`.xcdatamodeld` contents, ORM model classes, Prisma or SQL migrations, Room entities) and take each relation from a declared relationship or foreign key. Draw `from` the "one" side `to` the "many" side, with `"card": "1 : many"` and the relationship name as `label`; add "cascade" when the delete rule is cascade. A link that exists only as a plain id column with no declared relation is `"dashed": true` and labelled as such.
- **A relation from an entity to itself** cannot be drawn; put it in the entity's `note`.
- **The caption says what the reader must know to work with these entities**: where answers are actually stored, which flag marks unsynced rows, what cascades.

## Steps

1. **Map the repo.** `git ls-files` (or `ls`), read README, manifests (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `Podfile`, `build.gradle`), and entry points (`main`, `cli`, `app`, router files, `index.*`). Also check `git status`: uncommitted files are part of the project. Note the layers and the runtime ports.
2. **Find the data.** Look for schema files and model definitions (`*.xcdatamodeld`, `schema.prisma`, `models.py`, `*.sql` migrations, `@Entity` classes, Mongoose schemas), the code that opens each store, and the API payload types. List every entity with its declared relations before choosing what to draw; a short script over the schema file is more reliable than reading it by eye.
3. **Find the flows.** Grep route definitions, CLI commands, queue/cron handlers, UI event handlers. For each candidate flow, follow it by reading the code from trigger to final write/response and note the file and function at each hop.
4. **Write the spec** as JSON (see `examples/pocket-library.json` in this skill's folder for a complete one with all three tabs). Save it in the scratchpad or a temp directory, not the repo, unless the user wants it kept.
5. **Render**: `python3 <skill folder>/scripts/render.py spec.json out.html`, where `<skill folder>` is the directory this SKILL.md is in (for a personal install, `~/.claude/skills/project-flow-diagram`). It needs Python 3 only, no packages. A third argument, a directory, also writes each figure as a standalone SVG for a README or a document.
6. **Check it.** Take a headless Chrome screenshot, then read the image: `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --screenshot=$PWD/out.png --window-size=1120,2800 file://$PWD/out.html` (on Linux or Windows use `google-chrome`, `chromium` or `chrome.exe` with the same flags; with no Chrome, use whatever browser or screenshot tool the session has). Make the window taller than the page needs; the bottom is blank. The screenshot shows the first tab only: take one per tab by adding `?tab=tab-flows` and `?tab=tab-data` to the file URL. Look for:
   - an arrow that runs through a block, or two arrows that overlap;
   - a label sitting on a block, or an arrowhead touching a layer name;
   - text that overflows its block, or a file path cut off;
   - a flow figure whose arrows do not follow the numbers.

   Fix the spec (reorder blocks, rename layers, shorten text) and re-render. To check the light theme too, copy the HTML and add `data-theme="light"` to the `<html>` tag.
7. **Deliver.** Tell the user where the HTML is. If an artifact tool is available, publish the HTML as an artifact (private by default) and give the link; say "created", not "published". Offer to add flows rather than guessing at more.

## Spec format

```json
{
  "title": "...", "subtitle": "...", "name": "2-4 word page title (optional)",
  "architecture": {
    "heading": "...", "caption": "the claim the figure shows",
    "layers": ["Entry points", "API", "Modules", "Storage"],
    "rows": [[node, node], [node]],
    "edges": [{"from": "id", "to": "id", "label": "fetch /api/*", "dashed": false}]
  },
  "flows": [{
    "heading": "Name: what it does", "short": "optional jump-bar label",
    "caption": "...", "per_row": 3,
    "steps": [node, node, [nodeA, nodeB], node]
  }],
  "data": {
    "intro": "optional line under the tab",
    "stores": {"heading": "...", "caption": "...", "layers": [...], "rows": [[node]], "edges": [...]},
    "models": [{
      "heading": "Orders: an order and its lines", "short": "Orders",
      "store": "Offline database (SQLite)", "caption": "...",
      "layers": ["Order", "Lines"],
      "rows": [[entity], [entity, entity]],
      "relations": [{"from": "Order", "to": "OrderLine", "card": "1 : many", "label": "lines · cascade", "dashed": false}]
    }]
  }
}
```

`node` = `{"id": "...", "kind": "ui|cli|api|logic|data|model|external|other", "title": "...", "files": ["path/file.py: fn()"], "note": "optional"}`

`entity` = a node plus `"main": true|false` and `"fields": ["id: Int64", "orderId: Int64", "isSynced: Bool"]`. Its `kind` defaults to `entity`; use `dto` for an API payload type. `main` also works on a store block.

- `data` is optional; leave it out for a project that stores nothing. `data.stores` and each model are laid out and routed like the architecture figure, so the same rules apply (rows top to bottom, every `from`/`to` an id in `rows`).
- `architecture.rows` are top to bottom, nodes spread evenly across a row. `layers` names them in the same order. Edges leave the bottom of the source and enter the top of the target (or run beside it, for neighbours in one row). The renderer gives each arrow its own lane and sends skip-layer arrows down the side; you only list `from`, `to` and `label`.
- `flows[].steps` run left to right, wrapping after `per_row`. A nested list is parallel branches.
- Colours come from `kind`; the legend lists only the kinds you used.
- Every `from`/`to` must be a node `id` in `rows`; the renderer stops with a message if not.

## Common mistakes

- Putting every flow into the architecture figure. Keep the architecture to layers; the paths belong in flows.
- Block titles that name a concept ("Processing") with no file. If it has no file, it is not a code path.
- Listing directories instead of the file that does the work.
- A row with five or six blocks, or an edge from every block to every other. Merge blocks or move the detail to a flow.
- One data-model figure holding every table, or an entity listing every column. Split by domain; keep key fields.
- A relation drawn because two fields share a name. If the schema does not declare it, it is dashed or absent.
- Drawing a server database from guesswork. If its schema is not in the repo, the block says so.
- Skipping the visual check. Long paths wrap; confirm nothing overflows or overlaps.
