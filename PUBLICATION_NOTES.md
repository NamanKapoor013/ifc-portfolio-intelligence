# Publication notes

This package combines the two Databricks source exports. Original source directory names and both agent notebook versions (including the empty notebook) were retained. The app folder was placed at `app/`; the empty root README was replaced by a portfolio README. The original technical README was retained unchanged, so its historical folder references differ from this repository layout.

## Source redactions only

- `00_setup/00_config/grant_access.py`: seven personal email addresses replaced with numbered authorized-principal placeholders. Original grant statements remain unchanged otherwise; they include broad privileges and are not safe default deployment instructions.
- `02_agent/03_build_agent/build_agent.py` and `02_agent/03_build_agent/03_build_agent.py`: original Genie space ID replaced with `REPLACE_WITH_GENIE_SPACE_ID`.
- `02_agent/02_agent_capabilities/capabilities.py`: original app principal UUID replaced with `REPLACE_WITH_APP_PRINCIPAL_ID`.

All other original files in the package are byte-for-byte identical to the supplied exports. No executable behavior was refactored; the redacted notebooks need valid environment-specific values before use. Original export archives remain untouched. Databricks ZIP manifest metadata was omitted.

## Before publishing publicly

- Obtain permission from all team members and confirm the challenge rules allow sharing code, case-specific analysis, names, branding and architecture. Review the original architecture image for any internal details.
- The demo video is deliberately omitted until permission and visual/audio privacy review are complete.
- The original datasets, dashboard export and live Genie configuration are not provided in these ZIPs. No synthetic substitute is fabricated.
- Source text was screened for common credential patterns and known workspace identifiers; this is not a comprehensive security audit. No live execution or deployment was performed.
- No license was added because ownership and licensing permission have not been established.

## GitHub attribution

Invite teammates as collaborators in repository Settings → Collaborators using their confirmed GitHub usernames. The README credits the original team independently of GitHub's automated Contributors graph, which reflects qualifying commits. Do not fabricate historical authorship or commits.
