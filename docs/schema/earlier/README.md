# Earlier detailed schema (3–4 December 2026)

The first physical design: 16 tables, 116 columns, brand × zone × week grain, built around a UK + US candidate brand, with "not available" for data with no public source. After the mentor reviews it was replaced by the simpler final ER diagram ([../er_diagram_simple.png](../er_diagram_simple.png)), which the dataset follows. These files are kept only as a record of how the design developed; see the [change log](../er_change_log.md).

`make schema er` regenerates these files; `make validate` loads a brand into this earlier schema.
