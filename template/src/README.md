# Source

Give each track its own folder, so ownership follows the layout:

```text
src/
  api/    owned by API
  web/    owned by WEB
```

- Keep business rules separate from frameworks, storage and outside services.
- Put shared interfaces where one track owns them. Other tracks ask for changes.
- When you add a top-level folder, add it to `docs/track_ownership.toml` in the same PR.
