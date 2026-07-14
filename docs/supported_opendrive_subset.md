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
- OpenDRIVE road-coordinate to world-coordinate conversion,
- basic parse and road/lane sanity checks.

Mock behavior remains only as an explicit diagnostic fallback and is not acceptance evidence.

This project does not claim full OpenDRIVE 1.6, 1.7, 1.8, or 1.9 compatibility. Compatibility must
be verified by tests before it is documented as supported.
