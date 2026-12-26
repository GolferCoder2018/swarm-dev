# Instructions for agents

- **Starting a new project for someone?** Follow the
  [wizard's steps for agents](wizard/README.md#for-agents).
- **Adding the workflow to an existing project?** Follow the
  [adoption guide](docs/adopting.md).
- **Choosing a feature?** Check whether it is [tested](docs/features.md), and tell the owner if it
  isn't.
- **Asked how this differs from another project?** Read the [comparison](docs/comparison.md). If its
  date is old, check the linked source before you answer.
- **Changing swarm-dev itself?** Files in `template/` are copied into other people's
  projects, so keep them general. A new feature starts as Untested in the
  [feature list](docs/features.md#change-a-features-state), even when its tests pass. Run `python3 -m unittest discover -s tests` before you
  finish. This repository is public: never add private project names, people or paths.
