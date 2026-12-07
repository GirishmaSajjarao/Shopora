# Troubleshooting

For unexpected Promptfoo results, run the offline suite. A normal failed assertion can return exit code 100 and populate an error message. The adapter uses the report grade and verified failure reason.

For editor import diagnostics, select Python 3.12 with the project development dependencies or use the backend container. Docker runs Python 3.12. The local Python 3.15 interpreter does not reflect container dependency availability.

If Docker reports a Windows paging-file error while invoking its registry credential helper, try building each service separately before recreating the services.


## VS Code dependencies

From the shopora folder, run docker compose build backend, then open that folder in VS Code and choose Dev Containers: Reopen in Container. The supplied .devcontainer configuration uses the built backend image with Python 3.12 and the real framework dependencies. It starts a separate editor container and leaves the Compose database volume out of the editor container.
