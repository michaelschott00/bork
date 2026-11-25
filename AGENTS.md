# Dev envrionment

You're running inside a container built from compose.yml and Dockerfile.
Docker itself is not available inside this environment.

Before starting on a new task, check if you have all dependencies you need
(including development tools). If you need anything installed, add it to the
Dockerfile and/or compose.yml. Make sure to put system packages under
packages.txt, which works like a requirements.txt file for apt packages. Then
ask me to rebuild the container before you get started.
