# Release assumptions

- Existing Windows installation through Step 9 with Accuracy & Voice. The optional Step 10 layer can already be present. Python 3.13, Node and the installed lockfile are available. This archive requires the existing project.
- Single trusted Windows owner on loopback. The app is not a multi-user network service. The user chooses the microphone, screen and every import. Device prompts and site grants remain browser controlled.
- The approved profile overrides Sumedh Nikam. The wizard runs once per browser origin for this release. A dismissed, unfinished wizard can reopen. Choosing a new profile value requires confirmation. Existing data is retained.
- Auto theme follows local time. Daily briefing auto-open is off until enabled. Browser day selection uses the PC date. Briefing content uses Pune and India time. Health ring scales are visual references, not clinical targets.
- Mock integrations and template reasoning remain the default without credentials or downloaded models. Browser recognition can require vendor processing. Input and playback depend on browser support, user consent and available voices.
- Desktop packaging targets Windows NSIS with the independent local API. The shell does not bundle the database, server, model files, tokens or recordings.
