"""What the product does, one package per area.

A package may import only from the ones listed before it here, and
tests/test_architecture.py fails the build when one does not:

    common      which signals are current, shared list queries, run traces
    graph       companies and nodes: name resolution, mapping, neighbours
    documents   adding a document, dividing it into segments, indexing it
    signals     extracting signals from segments, grounding and deduping them
    ask         answering a question with citations
    theses      theses, candidate evidence, the judge, the agent
    evaluation  scoring extraction against labelled cases
    reports     the dashboard and the weekly report

ask, theses and evaluation do not import each other.
"""
