# splent_feature_projects

The `projects` feature of a [SPLENT](https://splent.io) product line.

A SPLENT feature is a Python package that a product composes with others:
its models, routes, services, templates and hooks are registered when the
product starts. What this feature provides and requires is listed in the
`[tool.splent.contract]` section of `pyproject.toml`, which
`splent feature:contract --write` keeps in sync with the source.

## What it does

Projects, active and past. `/projects` lists the published projects grouped
by status, and `/projects/<slug>` shows one of them. A project that is not
published stays out of the list and its page answers 404.

The panel manages the projects at `/admin/projects`, where they are added,
edited, moved to another group and deleted. The admin form follows the
columns of the `Project` model, so the fields a refinement adds to it (an
acronym, a funding agency, dates) are saved with no change here.

## Access

The published list and detail pages are public. The screens under
`/admin/projects` open to accounts with the `admin` or `staff` role, and
the sidebar shows their link to those accounts only. Any other signed-in
account gets 403, and a visitor who is not signed in is sent to the login
page.

A product cannot change these roles. No setting reads them, and a
refinement can override the templates and the sidebar hook but not the
gate on these routes, so opening the screens to another role takes a change
to this feature.

## Use it in a product

```bash
splent feature:add splent_feature_projects
```

## Develop

```bash
splent feature:test splent_feature_projects
splent feature:contract splent_feature_projects
```

## Release

```bash
splent feature:release splent_feature_projects --dry-run --bump patch
splent feature:release splent_feature_projects
```

The first command rehearses the release and changes nothing. The second
publishes it to the git forge and to PyPI, and a PyPI version is permanent.
