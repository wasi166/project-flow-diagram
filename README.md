# project-flow-diagram

An agent skill that reads a codebase and draws it: one self-contained HTML page with the **architecture**, one figure per **code flow**, and the **data models**, where every block names the source file and function behind it.

It works with Claude Code and any other agent that loads `SKILL.md` skill folders.

![The rendered page, on the Data models tab](docs/page-tabs.png)

## What you get

Ask your agent to "diagram this project" and it produces a single HTML file (inline SVG, light and dark themes, no dependencies) with three tabs.

### 1. Architecture

The layers of the project and which part calls which. Every arrow is labelled with what travels along it.

![Architecture figure](docs/architecture.svg)

### 2. Flows

One figure per path through the code: a user action, a request, a job. Steps are numbered, parallel work is framed, and each block is `path/file: function()` so you can open the code at every hop.

![Flow figure: check out](docs/flow-check-out.svg)

![Flow figure: sync](docs/flow-sync.svg)

### 3. Data models

First, where the data lives: the offline database, the server database, key stores.

![Data stores figure](docs/data-stores.svg)

Then one entity-relation figure per domain. Main entities are marked, each entity lists its key fields, and every relation shows its cardinality and delete rule. A dashed line is a link by plain id with no declared foreign key.

![Data model figure: device](docs/data-model-device.svg)

![Data model figure: server](docs/data-model-server.svg)

The figures above come from [`examples/pocket-library.json`](examples/pocket-library.json), a spec for a fictional app. The full rendered page is [`examples/pocket-library.html`](examples/pocket-library.html) (download it and open it in a browser).

## Install

### Ask your agent

Paste this to your agent:

> Install the skill from https://github.com/wasi166/project-flow-diagram

The section below tells the agent exactly what to do.

### Instructions for agents

The repository root **is** the skill folder (`SKILL.md` is at the top level). To install it:

1. Clone the repository into the skills directory, keeping the folder name `project-flow-diagram`.

   Personal install for Claude Code on macOS or Linux (available in every project):

   ```bash
   git clone https://github.com/wasi166/project-flow-diagram.git ~/.claude/skills/project-flow-diagram
   ```

   Personal install for Claude Code on Windows (PowerShell):

   ```powershell
   git clone https://github.com/wasi166/project-flow-diagram.git "$env:USERPROFILE\.claude\skills\project-flow-diagram"
   ```

   Project install (only this repository; run from the project root):

   ```bash
   git clone https://github.com/wasi166/project-flow-diagram.git .claude/skills/project-flow-diagram
   ```

   For another agent, clone into that agent's own skills directory instead.

2. If the target folder already exists, do not overwrite it. Run `git -C <that folder> pull` to update it, or ask the user.

3. Check the install by rendering the bundled example (needs Python 3, no packages):

   ```bash
   python3 ~/.claude/skills/project-flow-diagram/scripts/render.py ~/.claude/skills/project-flow-diagram/examples/pocket-library.json /tmp/pocket-library.html
   ```

   It should exit silently and write the HTML file. On Windows use `python` if `python3` is not found.

4. Tell the user the skill is installed and that a new session may be needed before it appears in the skill list.

There is nothing to build and nothing to configure.

### Update

```bash
git -C ~/.claude/skills/project-flow-diagram pull
```

## Use

Once installed, ask in plain words. For example:

- "Diagram how this project is set up."
- "Show me the flow from the login button to the database."
- "What are the data models in this app and how are they related?"
- "Map the checkout request path, with file names."

In Claude Code you can also run `/project-flow-diagram`.

The agent then:

1. Maps the repository: manifests, entry points, schema files.
2. Traces each flow by reading the code from trigger to final write or response.
3. Reads the schema (Core Data model, ORM classes, Prisma, SQL migrations and so on) for entities and declared relations.
4. Writes a JSON spec and renders it with `scripts/render.py`.
5. Screenshots each tab and checks it for overlaps and cut-off text before handing it over.

## What makes the output trustworthy

- **Evidence only.** Every file and function in a block is one the agent opened or searched for. Nothing is written from memory or from the README alone.
- **Relations come from the schema.** A relation is drawn only when the schema declares it. A link that exists only as a plain id column is dashed and labelled as such.
- **Missing schemas are stated.** If the server database is not in the repository, its block says so. No guessed tables.
- **Flows stay separate.** One path per figure, so nothing turns into a wall of arrows.

## Render a spec yourself

The renderer is a single Python file with no dependencies.

```bash
python3 scripts/render.py examples/pocket-library.json out.html
```

Add a directory as a third argument to also export every figure as a standalone SVG (this is how the images in this README were made):

```bash
python3 scripts/render.py examples/pocket-library.json out.html docs
```

Open one tab directly with `out.html?tab=tab-flows` or `out.html?tab=tab-data`.

### Spec format

```json
{
  "title": "...", "subtitle": "...",
  "architecture": {
    "heading": "...", "caption": "...",
    "layers": ["Entry points", "API", "Modules", "Storage"],
    "rows": [[node, node], [node]],
    "edges": [{"from": "id", "to": "id", "label": "fetch /api/*", "dashed": false}]
  },
  "flows": [{
    "heading": "Name: what it does", "caption": "...", "per_row": 3,
    "steps": [node, node, [nodeA, nodeB], node]
  }],
  "data": {
    "stores": {"heading": "...", "layers": [], "rows": [[node]], "edges": []},
    "models": [{
      "heading": "Orders: an order and its lines",
      "store": "Offline database (SQLite)",
      "rows": [[entity], [entity, entity]],
      "relations": [{"from": "Order", "to": "OrderLine", "card": "1 : many", "label": "lines · cascade"}]
    }]
  }
}
```

- `node` = `{"id", "kind", "title", "files": ["path/file.py: fn()"], "note"}`
- `kind` = `ui | cli | api | logic | data | model | external | entity | dto | other` (sets the colour)
- `entity` = a node plus `"main": true` and `"fields": ["id: Int64", "orderId: Int64"]`

Every section is optional. The full rules, including how to lay figures out well, are in [`SKILL.md`](SKILL.md).

## Requirements

- Python 3, to render. Standard library only.
- Chrome or Chromium, optional, for the agent's visual check of the page.

## Repository layout

```
SKILL.md                       instructions the agent follows
scripts/render.py              JSON spec -> HTML page (and optional SVGs)
examples/pocket-library.json   complete sample spec with all three tabs
examples/pocket-library.html   the sample, rendered
docs/                          images used in this README
```

## License

[MIT](LICENSE)
