# LiDAR Annotation QA Platform: project guide

One page for anyone, technical or not: **what it does, how it works, every feature, and how to make your own copy for your requirements.** The technical details are in the [README](https://github.com/olapuwarmanikanth-dev/lidar-annotation-qa-platform#readme).

## In one minute

A web app that checks 3D LiDAR annotation labels (the boxes drawn around cars, people and cyclists for self-driving data) automatically, and shows every problem in a 3D viewer. Annotation teams catch mistakes before delivery, and reviewers look only at what was flagged.

**Who it is for:** Annotation teams, QA leads and reviewers working on autonomous-vehicle or robotics data.

## How it works

1. Upload an annotation file (JSON or CSV). It is checked, and rejected rows come back with reasons. Each upload is stored as a fixed dataset version.
2. Run QA. 13 rules check every frame: 8 exact checks (class names, box sizes, coordinates, duplicate IDs, missing track IDs, class consistency, frame order, required attributes) and 5 warnings (sudden size change, position jump, heading flip, boundary drift, overlapping boxes).
3. Open a finding. The 3D viewer jumps to the exact object, with labels, heading marker, layer and class toggles and camera presets.
4. Review it: accept, reject, mark fixed, or waive with a reason. Every step is kept in history and the audit log.
5. Export the report as CSV or JSON, with exactly the filters you see on screen.

## All features

| Feature | What it means |
|---|---|
| Import | JSON/CSV with size, format and structure checks; rejected rows with reasons; immutable dataset versions |
| QA engine | 13 rules, driven by versioned rule sets, so the same data and rule version always give the same result |
| 3D viewer | boxes, labels, heading, toggles, legend, top/front/side views, frame stepping, deep link from a finding |
| Review workflow | new → in review → accepted/rejected → fixed, or waived with a reason; comments, assignees, history, audit log |
| Reports | CSV and JSON exports with rule-set and engine versions; protected against spreadsheet formula injection |
| Rule sets | admins edit thresholds and severities; each edit is a new version and old runs keep their version |
| Optional AI triage | suggests a triage; nothing changes until a reviewer accepts it |
| Roles | admin, reviewer, annotator, viewer |
| Guest demo | read-only guest sign-in on the live demo |

## Try it

- **Live demo:** https://lidar-qa-web.onrender.com (free hosting: the first visit after a quiet period can take 30–60 seconds). Choose **Guest (read-only)** on the sign-in page; no password needed.
- **Animated video guide:** [English](https://olapuwarmanikanth-dev.github.io/project-guide/?p=lidar&lang=en) · [తెలుగు](https://olapuwarmanikanth-dev.github.io/project-guide/?p=lidar&lang=te) · [हिन्दी](https://olapuwarmanikanth-dev.github.io/project-guide/?p=lidar&lang=hi) · [தமிழ்](https://olapuwarmanikanth-dev.github.io/project-guide/?p=lidar&lang=ta) · [ಕನ್ನಡ](https://olapuwarmanikanth-dev.github.io/project-guide/?p=lidar&lang=kn)
- **Run it yourself:** follow [the README](https://github.com/olapuwarmanikanth-dev/lidar-annotation-qa-platform#run-it). All sample data is fictional.

## Make your own copy for your requirements

### Option 1: no coding (about 5 minutes)

Open the [chat customizer for this app](https://olapuwarmanikanth-dev.github.io/project-guide/customize/?project=lidar-qa) and describe what you need in English, Telugu, Hindi, Tamil or Kannada. It shows the plan, then builds your copy in your browser and downloads it as a ZIP. Nothing is uploaded.

It can change:

- the product name in the title, header, sign-in page and API
- the accent colours (checked for readable contrast)

### Option 2: with a developer (bigger changes)

1. Fork or clone https://github.com/olapuwarmanikanth-dev/lidar-annotation-qa-platform.
2. Run it locally ([README](https://github.com/olapuwarmanikanth-dev/lidar-annotation-qa-platform#run-it)) and run its tests, so you know the starting point works.
3. Change what you need:

| Requirement | Where |
|---|---|
| Use your own data | upload files in the format in [docs/annotation-schema.md](annotation-schema.md) |
| Change limits and severities | edit the rule set in the app (admin); no code change needed |
| Add or change a rule | see [docs/qa-rule-catalogue.md](qa-rule-catalogue.md) and the QA engine described in [docs/architecture.md](architecture.md) |
| Turn AI triage on or off | see [docs/ai-assist.md](ai-assist.md) |
| Deploy | see [docs/deployment.md](deployment.md) |

4. Run the tests again before you use your copy.

**Before you use real data:** the demo uses only fictional data. Put real personal or company data in it only after your own security, privacy and legal checks.

## Licence

MIT: you may copy, change and use it, including commercially, as long as you keep the copyright and licence notice. See [LICENSE](../LICENSE).

Created and maintained by **Manikanth Olapuwar**: [LinkedIn](https://www.linkedin.com/in/manikanth-olapuwar-6aa813324) · [all projects](https://github.com/olapuwarmanikanth-dev)
