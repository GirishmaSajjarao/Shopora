# Full-stack deployment progress

- Inspected the local Docker and Pages architecture, existing workflow configuration, and cloud startup settings.
- Selected one Render Docker service with a persistent disk and prepared the Blueprint.
- Added a same-origin cloud image, cloud request controls, and an isolated CI smoke test.
- Cloud provisioning is blocked on billing approval and an authorized Render workspace. The hosted service environment still needs the owner?s credentials.
- The existing GitHub Pages URL is the public preview. No full-stack provider URL has been allocated.

- The 1-vCPU, 2-GB offline cloud smoke passed API regression, Pytest, Promptfoo and Chromium jobs, protected exports, and persisted reports after restart.
- The Blueprint conforms to Render?s published JSON Schema. The final constrained image smoke also passed after enabling cloud OTP and credential safeguards.
