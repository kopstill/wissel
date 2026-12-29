# Spec Delta

## MODIFIED Requirements

### Requirement: One global configuration file

The configuration SHALL be one TOML file at `$XDG_CONFIG_HOME/wissel/config.toml` when `XDG_CONFIG_HOME` is set to an absolute path, and at `~/.config/wissel/config.toml` otherwise, which includes a value that is empty or a relative path. The command SHALL accept an option that names another configuration file. This version SHALL NOT read configuration files inside projects.

#### Scenario: Default location

- **WHEN** `XDG_CONFIG_HOME` is unset, and no option names a file
- **THEN** the command reads `~/.config/wissel/config.toml`

#### Scenario: File named with an option

- **WHEN** the caller names another configuration file with the option
- **THEN** the command reads only that file

#### Scenario: Relative `XDG_CONFIG_HOME`

- **WHEN** `XDG_CONFIG_HOME` is `relative`, and no option names a file
- **THEN** the command reads `~/.config/wissel/config.toml`, and no file under the directory that it runs in

### Requirement: Paths of rule files

A path in the `[rules]` table SHALL be absolute or start with `~/`, and the leading `~` SHALL expand to the user's home directory. Any other path SHALL count as relative, which includes `~` alone and a path into another user's home directory, such as `~other/rules.md`.

#### Scenario: Path that starts with a tilde

- **WHEN** the configuration lists a path that starts with `~/` under `implementer`
- **THEN** the path expands to an absolute path in the home directory, which is passed to the review to use

#### Scenario: Relative path

- **WHEN** the configuration has a relative path under `reviewer` or `implementer`
- **THEN** the command reports an error that says to write an absolute path or one that starts with `~/` here

#### Scenario: Other paths that start with a tilde

- **WHEN** the configuration lists `~other/rules.md` or `~` alone under `implementer`
- **THEN** the command reports the same error as for a relative path
