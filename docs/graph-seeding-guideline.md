# How the graph is kept

The graph says which company works in which step of the supply chain, and how the
steps depend on each other. It is written by hand. No model adds to it, and adding
a document does not change it.

## What is in it

| Entry | Table | Count | What it says |
| --- | --- | --- | --- |
| Company | `Company` | 97 | One company. All but two have a ticker |
| Other name | `CompanyAlias` | 90 | Another name for a company, and where that name comes from |
| Node | `SupplyChainNode` | 18 | One step of the supply chain, such as HBM |
| Company link | `CompanyNodeExposure` | 96 | This company works in this step |
| Node link | `SupplyChainNodeRelation` | 41 | How one step depends on another |

All of it comes from two files: `backend/scripts/seed_supply_chain_graph.py`, and
`backend/scripts/seed_company_aliases.py` for the other names.

## What belongs in it

**A company**, when a document names it clearly, the stock exchange or its own site
confirms who it is, and it is not another name for one that is already there.

```text
國巨                 a company
YAGEO                another name for 國巨
Passive Components   a node, not a company
```

**Another name**, when it can be checked without trusting a model. For a listed
company the listing decides: its ticker, or the English name it is registered under.
A translation once called 金山電 "Kaimei", which is a different company. An alias
taken from it would have turned one mistake into a rule.

**A node**, when several companies or articles need it, no existing node fits, and it
will still make sense after today's news. An event, a price or a company is not a
node. If nothing fits a signal, its node stays empty, which is better than the
nearest wrong one.

**A company link**, to the step where the company's own product belongs, not to the
demand it benefits from. A maker of inspection machines for CoWoS belongs to
Equipment, and the link from Equipment to CoWoS says the rest. All 96 use the type
`exposed_to`.

**A node link**, when it holds beyond one company and one event, and a document or a
public page states it. The pages on record name a real purchase, or a step of the work.
Two nodes get one link at most, and nobody may supply themselves by a detour: the graph
page puts every customer to the right of its suppliers.

## Which end is the supplier

The arrow does not say. The type does:

| Type | Supplier | Customer |
| --- | --- | --- |
| `supplier_to`, `upstream_of` | From | To |
| `customer_of`, `downstream_of`, `depends_on` | To | From |
| `related_to` and the others | Neither | Neither |

"CoWoS `depends_on` ABF Substrate" points at the supplier. "Equipment `supplier_to`
CoWoS" points at the customer. Until week 11, Ask looked only at the arrow and called
ABF Substrate downstream of CoWoS.

## Adding something

1. Find it in a document, and note the document and the exact words. A public page will
   do for a node link that no document states. Check who the company is.
2. Add the row to the list in the right file, and the document to
   [the record of sources](history/week-09-graph-evidence.md).
3. Run the tests. They check that no name appears twice, that both ends of a link
   exist, that its type is known, that supply links never run in a circle, and that an
   alias matches its listing. They also know the counts above, so update those.
4. Have a person approve the rows. A link changes what every page shows and which
   evidence a thesis finds. An AI assistant may propose rows, but does not store them.
5. Store them. Both commands add what is missing and can be run again:

   ```bash
   .venv/bin/python -m backend.scripts.seed_supply_chain_graph
   .venv/bin/python -m backend.scripts.seed_company_aliases
   ```

6. Signals that were stored earlier do not change by themselves. The first command
   lists the names that are still not found. The second shows which stored signals
   would now get a company, and `--apply` links them:

   ```bash
   .venv/bin/python -m backend.scripts.report_unmapped_graph_entities
   .venv/bin/python -m backend.scripts.resolve_signal_companies
   ```

## What is missing

- **The links are less well backed than the signals.** A source is on record for 125 of
  the 137 links: a document for 113, and a public page for 12. The other 12 are makers
  of circuit boards and substrates from the first version. In the database itself
  almost no link names its document, and the pages say so.
- **Nobody from the industry has checked the links.** AI models proposed and reviewed
  the 32 that came in week 12, and the project's owner approved them.
- **Some companies stand alone.** 12 companies have no node. One step along the graph
  finds nothing for those.
- **Not every name is known.** 763 signals name a company, and 682 of them find it here.
  Most of the other 81 are names that come up once to three times.
- **One node never has a signal.** The extraction prompt does not list facility
  engineering, so its four links show on the pages and find no evidence.
- **A link has no weight.** Every one counts the same, whether it stands for most of a
  market or for one known order.
