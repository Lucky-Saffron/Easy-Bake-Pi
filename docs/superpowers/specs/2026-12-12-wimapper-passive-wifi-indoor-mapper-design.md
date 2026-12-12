# WiMapper — Passive WiFi Indoor Mapper — Design

**Status:** Draft for approval
**Date:** 2026-12-12
**Project:** Easy-Bake-Pi (Raspberry Pi recon rig)

## Intent and why

An operator conceals a device (in a bag or on their person), walks through a
target building tracing the interior walls, and afterward gets back a
**georeferenced map of the building's internal layout with every wireless
device placed on it** — each device carrying rich metadata (MAC, vendor,
encryption, channel, AP-or-client role, associations).

This is covert site reconnaissance for authorized security assessments: come
out of a walk-through knowing the rough floor plan and where the access
points, clients, phones and cameras are. It extends the existing Easy-Bake-Pi
rig, which already does passive WiFi survey (Kismet) and converts captures to
KML.

The design rests on one honest fact established during brainstorming: **a
passive WiFi scan cannot sense walls.** It hears signals, not geometry. So the
map's geometry is not reconstructed from the radio — it is traced by the
operator's own path, captured by motion sensors, and the WiFi data is placed
onto that path.

## Goals

- A single, self-contained, **concealable** unit that works while moving and
  transmits nothing (passive only).
- After a disciplined walk-through, produce:
  - a floor-plan **outline** of the walked interior (rough room/corridor
    geometry),
  - every observed wireless device placed on that outline with an uncertainty
    estimate,
  - full per-device metadata in a click-to-read form,
  - all **georeferenced** onto real-world overhead imagery.
- Output as **KML/KMZ**, viewable in Google Earth in both 2D and 3D, in the
  same viewer ecosystem the project already uses. (Note: this is a *new*
  exporter. The existing `kismetdb_to_kml` is GPS-track-based and does not work
  indoors; it is not reused.)
- Fit the existing rig: Kismet for capture, systemd service for boot/run,
  Alfa card for the survey, GPS puck for the anchor.

## Non-goals

- Survey-grade accuracy. Geometry is a rough outline; device positions are
  estimates with uncertainty, not measured coordinates.
- A live, on-device map during the walk. Map generation is post-walk
  processing.
- Through-wall sensing of people or motion (see "CSI" under Approaches — a
  possible separate future module, explicitly out of scope here).
- Active attacks. Deauthentication is a separate, existing part of the rig and
  is untouched by this tool.

## Anti-goals (failure even if it technically runs)

- Anything that forces the operator to hold, aim, or look at the device — that
  breaks concealment, which is the whole point.
- Dependence on cloud services or exotic/expensive hardware.
- A map so warped by sensor drift that it's unreadable after a normal walk.
- Interfering with the existing deauth/wardriving setup (e.g., the internal
  WiFi blacklist, interface selection).

## Constraints

- **Concealed + moving.** Rules out any optical sensor (a camera or LiDAR in a
  bag sees only the bag) and rules out stationary-sensor techniques.
- **Passive only.** RSSI and frame metadata; no active ranging (no FTM/Wi-Fi
  RTT, no probing).
- **Pi-class compute and battery.** Heavy processing may be deferred to a
  laptop after the walk.
- **RSSI is noisy indoors** (multipath, body attenuation). Device positions
  carry metre-scale uncertainty.
- **GPS works only at entry.** It anchors the start; indoors it drops out.
  Position error grows the deeper into the building the operator goes.
- **Operator discipline is part of the system.** Approach the entrance in a
  straight line from open sky (so GPS gives heading before entry), then: slow
  pace, trace the walls, walk the interior programmatically (consistently
  clockwise or counter-clockwise), and **return to the entry point** to close
  the loop.

## Approaches considered

**A — Operator supplies the floor plan; tool places devices on it.**
Rejected: it does not *generate* geometry (the operator does), and tapping
waypoints on a screen can't be done concealed.

**B — Pedestrian dead-reckoning (PDR) + WiFi drift-correction, GPS-anchored.
(CHOSEN.)** An onboard motion sensor traces the operator's path; the
wall-tracing walk makes that path the floor-plan outline; WiFi observations
place devices onto it; the deliberate return-to-start closes the loop for
drift correction; the GPS entry fix pins it all to real-world imagery.
Chosen because it is the only approach that generates geometry *and* survives
concealment while moving, and it reuses hardware already in the kit.

**C — Depth sensing (LiDAR, e.g. iPhone/iPad RoomPlan).**
Rejected: LiDAR is optical and needs an unobstructed view of surfaces;
concealment makes it impossible.

**E — Active ranging (FTM / Wi-Fi RTT, 802.11mc/az).**
Rejected. It is active and two-way (the device transmits ranging requests and
handshakes each AP), which is detectable by any wireless IDS and breaks the
covert premise. It ranges only APs that opt in as responders — it cannot range
clients (phones, cameras, laptops) at all, which are most of the targets — and
would only sharpen AP fixes, the targets RSSI already handles best. Enterprise
AP support is sparse (a maintained compatibility list exists because it is not
universal) and the Alfa card is not an FTM initiator, so it needs different
hardware. Net negative here. A non-covert, AP-position-focused variant could
justify FTM, but that is a different tool and out of scope.

**D — WiFi CSI (nexmon_csi) to "see" geometry.**
Rejected for this tool. CSI senses *moving people*, not static walls, and no
method reconstructs a floor plan from passive, single-antenna, *mobile* CSI —
that is unsolved research. Worse, CSI sensing assumes a *stationary* receiver;
a walking operator's own motion swamps the signal. CSI remains interesting as
a **separate future module** — a hidden, drop-and-leave presence/motion sensor
— but it is not part of this design.

## The design (decisions made)

### Hardware

- Raspberry Pi 4 or 5 (existing).
- Alfa USB WiFi adapter in monitor mode (existing) — passive capture.
- USB GPS puck (existing) — entry anchor and initial heading.
- **New:** a small I²C 9-DoF IMU (accelerometer + gyroscope + magnetometer),
  ~$15 (e.g. ICM-20948 or BerryIMU), wired to the Pi's I²C pins. A barometer
  (10-DoF) is a cheap future add for multi-floor; not required for v1.
- Everything concealable as one unit in a bag.

### Phase 1 — Capture (on the Pi, during the walk)

All streams are timestamped against **one shared wall-clock (Unix epoch)
timebase** so they can be fused afterward. This shared timebase is the single
most important capture requirement, and it needs care on the Pi (builder call,
resolved during review):

- Kismet (run unmodified) logs epoch time, and a Pi has no battery-backed RTC,
  so it boots to a bogus clock that can then **step** mid-walk when NTP or GPS
  time arrives — which would silently shear the IMU↔WiFi alignment the whole
  fusion depends on.
- Resolution: **set the clock from the GPS puck before capture begins**, have
  the IMU daemon log the same epoch clock as Kismet, and **suppress clock steps
  for the duration of the capture** (e.g. disable NTP stepping while capturing;
  record the monotonic↔epoch offset as a cross-check). Fusion is then a simple
  timestamp join.

- **WiFi:** Kismet on the Alfa interface, as the rig already does, logging every
  observed device to its kismetdb with timestamps and per-observation RSSI:
  MAC, vendor (OUI), encryption, channel, AP/client role, probe requests,
  AP↔client associations. Kismet channel-hops across 2.4/5 GHz by default, so
  each device yields **sparse, irregular RSSI samples** as the operator passes
  it (builder call: standard hopping, accept sparse data). This is why pace
  matters — walk slowly — and why device-position uncertainty tracks how many
  times each device was heard.
- **Motion:** a new capture daemon samples the IMU (~50–100 Hz) to a timestamped
  log.
- **GPS:** logged whenever a fix is available (primarily at/near entry).
- Starts concealed — auto-start on boot via a systemd service, matching the
  project's existing service pattern — and stops on a simple trigger (button,
  timer, or on return).

### Phase 2 — Processing (post-walk, on the Pi or offloaded to a laptop)

1. **Pedestrian dead-reckoning:** from the IMU, detect steps, estimate stride,
   track heading → a 2D trajectory in local (metres-from-start) coordinates.
2. **Loop closure / drift correction:** the return-to-start makes the walk a
   closed loop; the start↔end gap is the accumulated error, distributed back
   around the path to straighten it. Optionally reinforced by WiFi: when the
   same APs reappear at similar RSSI, constrain those path points to be near
   each other.
3. **Georeferencing:** the GPS fix + initial heading transform the local
   trajectory into real-world lat/long. Heading does **not** come from the
   magnetometer (unreliable indoors and near the body/electronics); it comes
   from a short **pre-entry GPS track** — the operator approaches the entrance
   in a straight line from open sky, and course-over-ground from successive
   fixes gives the heading while the fix settles (builder call, resolved during
   review; it adds one operator step — see discipline below). With no usable
   fix, output stays in local coordinates and says so. A wrong initial heading
   rotates the whole map about the entry point, so this step is load-bearing.
4. **Geometry inference:** the wall-traced perimeter path becomes a polygon
   outline — the rough floor plan.
5. **Device localisation:** for each device in the kismetdb, correlate its
   RSSI-over-time against the trajectory to estimate a position (observations
   pull the estimate toward the path points where the device was heard
   strongest), with an uncertainty radius.
6. **Export — KML/KMZ:** path as a LineString, inferred geometry as a Polygon,
   each device as a Placemark with a metadata balloon. Optional ground overlay
   for operator-supplied overhead imagery. Opens in Google Earth for 2D and 3D;
   KML altitude tags are reserved for future multi-floor stacking.

## What's left to the builder

- Specific IMU board and driver library.
- PDR specifics: step-detection thresholds, stride model (fixed vs. adaptive),
  how gyro and magnetometer are weighted for heading (magnetometer is
  unreliable indoors — treat as a weak prior).
- Loop-closure method: simple proportional correction vs. a pose-graph
  optimisation.
- RSSI→position model: weighted centroid vs. log-distance path-loss
  trilateration vs. particle filter, and the uncertainty model that follows
  from it.
- Implementation stack (Python is the natural fit: kismetdb parsing, numpy,
  simplekml, IMU over smbus).
- Capture-control UX: start/stop trigger and operator feedback.
- Overhead-imagery sourcing for the overlay (operator supplies image + corner
  coordinates, vs. fetching tiles).

## Operating envelope and acceptance bar

- **Target environment:** an office building — hallways, corridors, offices,
  meeting rooms. Not warehouses or campuses. This scale keeps a single
  return-to-start loop closure viable as the primary drift correction (with
  WiFi re-sighting constraints as reinforcement); warehouse-scale mid-walk
  correction points are explicitly out of scope for v1.
- **Map is "useful" when:** after the walk, the operator can read it and come
  away with a general, repeatable understanding of the path taken and the
  building's layout — enough to plan and re-walk it later. Architectural
  precision is not required; readability and correct topology (which rooms
  connect to which, off which corridor) are.
- **Device placement bar:** at minimum, correct **room-level** placement — the
  map directs the operator to the room a device is in. Closer is better;
  **within a few meters**, enough to then visually confirm the device, is the
  accepted target.
- **Validation:** there is no survey-grade ground truth, so success is checked
  by walking a known office, then confirming on the output that (a) the path
  and room topology are readable and match reality, and (b) a sample of devices
  resolve to the correct room. This is the agreed test method.

## Open scope assumptions (confirm at approval)

- **Single-floor v1.** Multi-floor is a stated future extension (needs a
  barometer and altitude-tagged KML); not built in v1 unless you say otherwise.
- **Processing is off-device by default** (laptop after the walk), with
  on-Pi processing as a nice-to-have.
- **Authorized use.** This is a reconnaissance tool for assessments the
  operator is authorized to perform, consistent with the rest of the rig.
