/* Blok Mawar — room data
 *
 * `x`     = [x1, y1, x2, y2] in pixels on the surveyed 1376x768 plan
 *           drawings. js/app.js maps them into the three.js world
 *           (70m x 35m footprint). Rects came from wall-detection on
 *           the drawings and were checked visually floor by floor.
 *
 * `doors` = [[side, atPlanPx, widthMetres?], ...]
 *           side is "n" | "s" | "e" | "w". `atPlanPx` is an ABSOLUTE
 *           plan coordinate along that wall — x for n/s walls, y for
 *           e/w walls. Using absolute coordinates is what keeps the
 *           opening of one room aligned with the opening of the room
 *           on the other side of the wall, so a doorway is actually
 *           walkable instead of being sealed by two offset gaps.
 *
 * Per-floor totals (drops / AP / CCTV / closet) match Section 4.1.1 of
 * the report; per-room numbers are an allocation of those totals.
 */

const IMG_W = 1376;
const IMG_H = 768;

const TYPE_META = {
  lab:     { label: "Laboratory",     color: "#7c5cd6" },
  office:  { label: "Office",         color: "#2f7fc4" },
  network: { label: "Network / Core", color: "#d1495b" },
  hall:    { label: "Hall",           color: "#c98a12" },
  common:  { label: "Common Area",    color: "#2f9e73" },
  core:    { label: "Vertical Core",  color: "#6b7a8f" },
};

/* Stairwell cores. stair-a sits inside the big north room on every
 * floor, stair-b only exists on the ground plan, stair-c occupies its
 * own cell between the IDF and the south band. */
const CORE_A = {
  id: "stair-a", coreKey: "stair-a", x: [225, 115, 335, 170],
  doors: [["s", 280, 3]],
};
const CORE_B = {
  id: "stair-b", coreKey: "stair-b", x: [400, 145, 460, 200],
  doors: [["w", 172, 3]],
};

const STAIR_C = {
  id: "stair-c", coreKey: "stair-c", type: "core", name: "East Stair Core",
  x: [631, 200, 717, 247],
  noLabel: true,
  pcs: 0, drops: 0, ap: 0, cctv: 0,
  vlan: "VLAN 20", vlanName: "NOC & Network Management", closet: "IDF",
  furn: { kind: "stair", walls: false },
  doors: [["w", 223], ["n", 674], ["s", 674]],
  desc: "East vertical circulation core connecting all four storeys. Enclosed by fire-rated partitions with a half-landing and two flights, and opens onto both the network room side and the laboratory band. Walk to the head of the flight to go up a storey, or back to its foot to go down.",
};

const FLOORS = [
  /* ---------------------------------------------------- GROUND */
  {
    id: "ground",
    label: "Ground Floor",
    short: "G",
    img: "floorplan/Gemini_Generated_Image(2).jpeg",
    cores: [CORE_A, CORE_B],
    stats: { drops: 86, ap: 8, cctv: 6, pcs: 60, closet: "MDF", area: "2,450 m²" },
    rooms: [
      {
        id: "g-open", type: "common", name: "Open Atrium & Lobby",
        x: [136, 115, 335, 386],
        pcs: 0, drops: 5, ap: 2, cctv: 1,
        vlan: "VLAN 90", vlanName: "Visitor / Guest Wi-Fi", closet: "MDF",
        furn: { kind: "lobby" },
        doors: [["e", 180], ["e", 316], ["s", 235, 5]],
        desc: "Double-height open lobby at the west end of the floor, with informal seating for group work. Served by captive-portal guest Wi-Fi with client isolation. The main entrance opens due south and the west stair core rises from here.",
      },
      {
        id: "g-collab", type: "common", name: "Student Collaboration Area",
        x: [335, 115, 460, 247],
        pcs: 0, drops: 4, ap: 2, cctv: 1,
        vlan: "VLAN 90", vlanName: "Visitor / Guest Wi-Fi", closet: "MDF",
        furn: { kind: "collab" },
        doors: [["w", 180], ["e", 225], ["s", 397]],
        desc: "Open collaboration zone beside the centre stair core, with round discussion tables and soft seating for quick group sessions. Doorways on three sides keep it on the main walking route.",
      },
      {
        id: "g-reception", type: "common", name: "Main Entrance & Reception",
        x: [335, 247, 460, 386],
        pcs: 0, drops: 7, ap: 1, cctv: 1,
        vlan: "VLAN 30", vlanName: "Academic & Admin Staff (Wired)", closet: "MDF",
        furn: { kind: "reception" },
        doors: [["w", 316], ["n", 397], ["e", 316], ["s", 397, 5]],
        desc: "Main entrance and visitor reception for Blok Mawar. Reception counter, visitor log workstation and access-control reader terminate here, with waiting seating along the south glazing.",
      },
      {
        id: "g-noc", type: "network", name: "NOC & Main Server Room",
        x: [460, 115, 631, 247],
        pcs: 0, drops: 8, ap: 1, cctv: 1,
        vlan: "VLAN 20 & VLAN 10",
        vlanName: "NOC & Network Management / Server Farm & Storage", closet: "MDF",
        furn: { kind: "noc", count: 1, racks: 4 },
        doors: [["w", 225], ["e", 157], ["e", 223], ["s", 527]],
        desc: "Ground Floor Network Operations Centre paired with the Main Server Room. Houses the HA server cluster, 100TB SAN, immutable backup NAS and the 32-channel NVR, with operator desks facing a four-panel Grafana video wall. Climate held at 18–21 °C with biometric + RFID access control.",
      },
      {
        id: "g-mdf", type: "network", name: "Main Distribution Frame (MDF) Room",
        x: [631, 115, 717, 200],
        pcs: 0, drops: 2, ap: 0, cctv: 0,
        vlan: "VLAN 10", vlanName: "Server Farm & Storage (MDF)", closet: "MDF",
        furn: { kind: "racks", count: 3 },
        doors: [["w", 157], ["s", 674]],
        desc: "Primary distribution room for the building. Holds the dual Cisco Catalyst 9500 L3 core switches, FortiGate NGFW HA pair, edge routers, the 20kVA online UPS and the 42U main rack — where the OM4 vertical risers and 24-core OS2 campus fibre terminate.",
      },
      Object.assign({}, STAIR_C, { id: "g-stairc", closet: "MDF" }),
      {
        id: "g-lab1", type: "lab", name: "Open Access Computer Lab 1",
        x: [460, 247, 594, 386],
        pcs: 30, drops: 30, ap: 1, cctv: 1,
        vlan: "VLAN 40", vlanName: "Open Access & PG Labs", closet: "MDF",
        furn: { kind: "lab", count: 30 },
        doors: [["w", 316], ["n", 527], ["e", 316]],
        desc: "Open-access lab with 30 workstations for general practical classes. Students authenticate through 802.1X; access to admin and NOC segments is blocked at the firewall.",
      },
      {
        id: "g-lab2", type: "lab", name: "Open Access Computer Lab 2",
        x: [594, 247, 717, 386],
        pcs: 30, drops: 30, ap: 1, cctv: 1,
        vlan: "VLAN 40", vlanName: "Open Access & PG Labs", closet: "MDF",
        furn: { kind: "lab", count: 30 },
        doors: [["w", 316], ["n", 674]],
        desc: "Second open-access lab, 30 workstations, cabled with Cat6A S/FTP back to the Ground Floor MDF patch panel. The east stair core opens directly onto this room.",
      },
    ],
  },

  /* ----------------------------------------------------- FIRST */
  {
    id: "first",
    label: "First Floor",
    short: "1",
    img: "floorplan/Gemini_Generated_Image(3).jpeg",
    cores: [CORE_A],
    stats: { drops: 92, ap: 9, cctv: 6, pcs: 50, closet: "IDF-1", area: "2,450 m²" },
    rooms: [
      {
        id: "f-offices", type: "office", name: "25× Academic Staff Offices",
        x: [136, 115, 631, 247],
        pcs: 25, drops: 30, ap: 3, cctv: 2,
        vlan: "VLAN 30", vlanName: "Academic & Admin Staff (Wired)", closet: "IDF-1",
        furn: { kind: "office", count: 25 },
        doors: [["s", 235], ["s", 464], ["s", 610], ["e", 157], ["e", 223]],
        desc: "Row of partitioned academic staff offices along the north wall, served by a corridor with doorways to each lab below. Wired ports use 802.1X EAP-TLS with full internal resource access; wireless roams on the enterprise WPA3 SSID.",
      },
      {
        id: "f-idf", type: "network", name: "IDF / Network Room (IDF-1)",
        x: [631, 115, 717, 200],
        pcs: 0, drops: 4, ap: 1, cctv: 1,
        vlan: "VLAN 20", vlanName: "NOC & Network Management", closet: "IDF-1",
        furn: { kind: "racks", count: 2, net: true },
        doors: [["w", 157], ["s", 674]],
        desc: "First-floor Intermediate Distribution Frame: 42U locked cabinet with the PoE+ access switch stack, 10G/25G OM4 uplinks to the Ground Floor MDF, metered PDU and a 6kVA online UPS with 60-minute runtime.",
      },
      Object.assign({}, STAIR_C, { id: "f-stairc", closet: "IDF-1" }),
      {
        id: "f-postgrad", type: "lab", name: "Postgraduate Research Lab",
        x: [136, 247, 335, 386],
        pcs: 25, drops: 27, ap: 1, cctv: 1,
        vlan: "VLAN 40", vlanName: "Open Access & PG Labs", closet: "IDF-1",
        furn: { kind: "lab", count: 25 },
        doors: [["n", 235], ["e", 316]],
        desc: "Postgraduate research lab with 25 high-spec workstations for thesis and publication work, sharing the research dataset repositories hosted on the SAN.",
      },
      {
        id: "f-seminar", type: "hall", name: "Seminar Room",
        x: [335, 247, 594, 386],
        pcs: 0, drops: 31, ap: 4, cctv: 2,
        vlan: "VLAN 40", vlanName: "Open Access & PG Labs", closet: "IDF-1",
        furn: { kind: "seminar", count: 40 },
        doors: [["n", 464], ["w", 316], ["e", 316]],
        desc: "40-seat seminar room for talks and workshops, with a presentation screen on the north wall. Two high-density ceiling APs hold RSSI ≥ −65 dBm at full occupancy. An adjoining compartment to the east serves as the backstage / preparation space for presenters and AV setup.",
      },
      {
        id: "f-backstage", type: "hall", name: "Seminar Room",
        x: [594, 247, 717, 386],
        noLabel: true, alias: "f-seminar",
        pcs: 0, drops: 0, ap: 0, cctv: 0,
        vlan: "VLAN 40", vlanName: "Open Access & PG Labs", closet: "IDF-1",
        furn: { kind: "storage" },
        doors: [["n", 610], ["n", 674], ["w", 316]],
        desc: "Backstage compartment of the Seminar Room, used for presenter preparation, AV staging and storage.",
      },
    ],
  },

  /* ---------------------------------------------------- SECOND */
  {
    id: "second",
    label: "Second Floor",
    short: "2",
    img: "floorplan/Gemini_Generated_Image(4).jpeg",
    cores: [CORE_A],
    stats: { drops: 118, ap: 8, cctv: 6, pcs: 105, closet: "IDF-2", area: "2,450 m²" },
    rooms: [
      {
        id: "s-ai1", type: "lab", name: "AI & Big Data Lab 1",
        x: [136, 115, 460, 247],
        pcs: 25, drops: 28, ap: 2, cctv: 1,
        vlan: "VLAN 50", vlanName: "AI, Big Data & Multimedia Labs", closet: "IDF-2",
        furn: { kind: "lab", count: 25 },
        doors: [["s", 235], ["s", 397], ["e", 180]],
        desc: "First of two AI & Big Data labs (25 workstations), split into enclosed analysis pods. Traffic sits on a high-throughput QoS queue with a priority path to the compute cluster and SAN.",
      },
      {
        id: "s-cyber", type: "lab", name: "Cybersecurity Research Lab",
        x: [460, 115, 631, 247],
        pcs: 25, drops: 28, ap: 2, cctv: 1,
        vlan: "VLAN 60", vlanName: "Cybersecurity Research Sandbox", closet: "IDF-2",
        furn: { kind: "lab", count: 25 },
        doors: [["w", 180], ["e", 157], ["e", 223], ["s", 545]],
        desc: "Isolated malware analysis and penetration-testing sandbox. VLAN 60 is encapsulated in a dedicated VRF terminated on the NGFW — no lateral reach to admin servers or the campus backbone.",
      },
      {
        id: "s-idf", type: "network", name: "IDF / Network Room (IDF-2)",
        x: [631, 115, 717, 200],
        pcs: 0, drops: 3, ap: 1, cctv: 1,
        vlan: "VLAN 20", vlanName: "NOC & Network Management", closet: "IDF-2",
        furn: { kind: "racks", count: 2, net: true },
        doors: [["w", 157], ["s", 674]],
        desc: "Second-floor IDF: 42U cabinet, PoE+ access switch stack, 10G/25G OM4 uplinks to the MDF and a dedicated 6kVA online UPS.",
      },
      Object.assign({}, STAIR_C, { id: "s-stairc", closet: "IDF-2" }),
      {
        id: "s-ai2", type: "lab", name: "AI & Big Data Lab 2",
        x: [136, 247, 335, 386],
        pcs: 25, drops: 28, ap: 1, cctv: 1,
        vlan: "VLAN 50", vlanName: "AI, Big Data & Multimedia Labs", closet: "IDF-2",
        furn: { kind: "lab", count: 25 },
        doors: [["n", 235], ["e", 316]],
        desc: "Second AI & Big Data lab with 25 workstations, mirrored to Lab 1 for parallel teaching sessions.",
      },
      {
        id: "s-multimedia", type: "lab", name: "Multimedia & Digital Innovation Lab",
        x: [335, 247, 717, 386],
        pcs: 30, drops: 31, ap: 2, cctv: 2,
        vlan: "VLAN 50", vlanName: "AI, Big Data & Multimedia Labs", closet: "IDF-2",
        furn: { kind: "lab", count: 30 },
        doors: [["n", 397], ["n", 545], ["n", 674], ["w", 316]],
        desc: "30-seat multimedia and digital innovation lab for rendering and editing workloads, with two ceiling APs covering the full depth of the room.",
      },
    ],
  },

  /* ----------------------------------------------------- THIRD */
  {
    id: "third",
    label: "Third Floor",
    short: "3",
    img: "floorplan/Gemini_Generated_Image(5).jpeg",
    cores: [CORE_A],
    stats: { drops: 126, ap: 9, cctv: 6, pcs: 85, closet: "IDF-3", area: "2,450 m²" },
    rooms: [
      {
        id: "t-offices", type: "office", name: "25× Academic & Administrative Offices",
        x: [136, 115, 631, 247],
        pcs: 25, drops: 34, ap: 3, cctv: 2,
        vlan: "VLAN 30", vlanName: "Academic & Admin Staff (Wired)", closet: "IDF-3",
        furn: { kind: "office", count: 25 },
        doors: [["s", 235], ["s", 464], ["s", 610], ["e", 157], ["e", 223]],
        desc: "25 academic and administrative offices along the north wall, on the staff VLAN with EAP-TLS port-based access control. A corridor with doorways gives onto each lab below.",
      },
      {
        id: "t-idf", type: "network", name: "IDF / Network Room (IDF-3)",
        x: [631, 115, 717, 200],
        pcs: 0, drops: 4, ap: 1, cctv: 1,
        vlan: "VLAN 20", vlanName: "NOC & Network Management", closet: "IDF-3",
        furn: { kind: "racks", count: 2, net: true },
        doors: [["w", 157], ["s", 674]],
        desc: "Top-floor IDF cabinet — final OM4 riser termination, PoE+ access switches, metered PDU and 6kVA UPS.",
      },
      Object.assign({}, STAIR_C, { id: "t-stairc", closet: "IDF-3" }),
      {
        id: "t-net1", type: "lab", name: "Advanced Networking Lab 1",
        x: [136, 247, 335, 386],
        pcs: 30, drops: 33, ap: 2, cctv: 1,
        vlan: "VLAN 70", vlanName: "Advanced Networking Labs", closet: "IDF-3",
        furn: { kind: "lab", count: 30 },
        doors: [["n", 235], ["e", 316]],
        desc: "Routing and switching lab, 30 workstations on dedicated lab pod VLANs with SPAN/mirroring enabled for packet-capture exercises.",
      },
      {
        id: "t-net2", type: "lab", name: "Advanced Networking Lab 2",
        x: [335, 247, 594, 386],
        pcs: 30, drops: 33, ap: 2, cctv: 1,
        vlan: "VLAN 70", vlanName: "Advanced Networking Labs", closet: "IDF-3",
        furn: { kind: "lab", count: 30 },
        doors: [["n", 464], ["w", 316], ["e", 316]],
        desc: "Second advanced networking lab, 30 workstations, mirrored pod layout for practical assessments.",
      },
      {
        id: "t-conf", type: "hall", name: "Conference Room (30 pax)",
        x: [594, 247, 717, 386],
        pcs: 0, drops: 22, ap: 1, cctv: 1,
        vlan: "VLAN 30", vlanName: "Academic & Admin Staff (Wired)", closet: "IDF-3",
        furn: { kind: "conference", count: 14 },
        doors: [["n", 610], ["n", 674], ["w", 316]],
        desc: "30-seat conference room for meetings and viva sessions, with a boardroom table, a dedicated ceiling AP and a VoIP conference endpoint.",
      },
    ],
  },
];

export { IMG_W, IMG_H, TYPE_META, CORE_A, CORE_B, FLOORS };
