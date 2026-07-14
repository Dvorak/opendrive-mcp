# Supported OpenDRIVE Subset

First-stage support follows the practical capabilities of `pageldev/libOpenDRIVE`, including its
OpenDRIVE 1.4 target.

The current default implementation uses libOpenDRIVE through C++ CLI tools for:

- map summary counts and total road length,
- road listing,
- road reference-line geometry segment summaries,
- road predecessor, successor, and neighbor declarations,
- junction connections, lane links, priorities, and controllers,
- lane listing for a selected road,
- lane-section-aware lane summaries, including center lanes and lane predecessor/successor IDs,
- resolved directed lane connectivity across lane sections, road links, and junctions, with endpoint
  identities formed from road ID, lane-section start, and lane ID,
- driving-lane discovery that retains each lane section instead of merging repeated lane IDs,
- OpenDRIVE road-coordinate to world-coordinate conversion,
- basic parse and road/lane sanity checks.

`get_lane_summary` exposes raw declared predecessor and successor lane IDs. Those values are scoped
to lane sections and do not by themselves form a directed graph; `get_lane_connectivity` resolves
the graph into public `from` and `to` endpoint aliases. `find_driving_lanes` is intentionally
limited to lanes declared as `driving`; it does not establish route, safety, or scenario suitability.

Deferred capabilities are candidates for a later `opendrive-mcp-server` phase only after separate
semantic admission and real-backend verification. Deferral does not assign work to ScenarioCraft.
Scenario-specific decisions, including actor placement and scenario-family behavior, remain outside
this project.

Mock behavior remains only as an explicit diagnostic fallback and is not acceptance evidence.

This project does not claim full OpenDRIVE 1.6, 1.7, 1.8, or 1.9 compatibility. Compatibility must
be verified by tests before it is documented as supported.
