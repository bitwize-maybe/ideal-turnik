# Интеграция runtime агента

Feature предназначена для контейнера-потребителя с существующим непривилегированным
пользователем. `username` по умолчанию равен `atlas`; HOME определяется через passwd.
Feature не создаёт пользователя, не устанавливает агентские бинарники и не выдаёт
привилегии хоста.

## Сборка

`install.sh` устанавливает реализации и root-owned settings в
`/usr/local/libexec/devcontainer/features/agent-runtime/`, затем регистрирует
обработчики в `hooks/create/` и `hooks/start/`. Во время сборки не читаются runtime
монтирования, не клонируются dotfiles и не запускается gateway.

TLS-переменные указывают на `/usr/local/share/agent-runtime/ca-bundle.pem`,
root-owned ссылку на `~/.config/agents/ca-bundle.pem` выбранного пользователя.
`DBUS_SESSION_BUS_ADDRESS` использует стабильную ссылку
`/usr/local/share/agent-runtime/bus`.

Feature также устанавливает root-owned файл
`/usr/local/libexec/devcontainer/env.d/20-agent-runtime.sh`. Диспетчеры загружают
его перед runtime-обработчиками, явно экспортируя полный D-Bus адрес и все пять
TLS-переменных. Это сохраняет значения с `=` независимо от передачи окружения
запускающим инструментом. Область действия — диспетчер и его потомки, не родительский
shell. Metadata `containerEnv` сохраняется для остальных процессов контейнера;
проверки runtime-предпосылок не ослабляются.

Bundle существует только после runtime-подготовки. Скачивания во время сборки
должны использовать системный CA bundle, а не этот runtime-путь. Feature объявляет
мягкий порядок установки после известных tooling и consumer Features.

## Runtime

Потребитель явно выбирает `consumer/runtime-hooks`, `consumer/ssh-trust` и эту
Feature с одинаковым `username`, а затем вызывает диспетчеры из `devcontainer.json`.
Пример подключения приведён в корневом README. Автоматических lifecycle-деклараций
или `dependsOn` нет.

В этапе create обработчик `20-agent-ca.sh` проверяет пользователя, HOME, ссылки,
шину и файлы PKI, затем атомарно создаёт приватный CA bundle из системных CA,
`caddy-ca.crt` и `a2a-ca.crt`. Обработчик `40-agent-dotfiles.sh` клонирует отсутствующий
checkout chezmoi или повторно использует существующий без fetch/reset, применяет
dotfiles, устанавливает TPM и синхронизирует плагины Neovim.

В этапе start обработчик `20-agent-ca.sh` обновляет bundle, а
`30-agent-gateway.sh` отсоединяет выбранный launcher. Логи дописываются в
`$HERMES_HOME/gateway.log` или `~/.hermes/gateway.log`. Foreground-успех не означает
готовность gateway. Управление блокировками, портами и повторным запуском остаётся
за launcher; supervisor не добавляется.

## Параметры и доступ

- `busMode=filtered`: ожидается `/run/devcontainer-secrets/bus`, предоставленный
  фильтрующим host proxy. Каталог должен быть смонтирован read-only потребителем.
- `busMode=session`: ожидается `/run/host-session-bus`. Подключите
  `consumer/session-bus` явно; это полная шина, не изоляция только Secret Service.
- `gatewayMode=slot`: запускается `~/.local/bin/agent-slot-up`.
- `gatewayMode=dedicated`: запускается `~/.local/bin/agent-hermes-a2a` под существующей
  блокировкой `a2a-gateway.lock`.

Потребитель предоставляет read-only монтирования:

| Назначение | Содержимое |
| --- | --- |
| `/run/host-ssh/known_hosts` | Проверенный читаемый regular known_hosts для ssh-trust |
| `/run/agent-pki` | `clients.json`, `endpoint.crt`, `endpoint.key`, `caddy-ca.crt`, `a2a-ca.crt` |

Сеть, UID mapping, SSH-аутентификация, `AGENT_DOTFILES_REPO`, `AGENT_SLOT`,
`AGENT_HOST`, `OLLAMA_HOST`, адреса и порты остаются решениями потребителя.
Ключи и сертификаты не встраиваются в образ. Read-only монтирование сокета
не ограничивает разрешённые через него D-Bus вызовы.

Базовый образ предоставляет Git, OpenSSH, chezmoi, tmux, Neovim, Bash, coreutils,
системные CA и выбранных агентов. Для persistent whole-home установки Hermes
используется `consumer/hermes-home`; домашний том может скрыть пользовательские
файлы Hermes из tooling-образа.

Повторное применение не заменяет существующий checkout dotfiles и не обновляет
сохранённый known_hosts. Состояние HOME не мигрируется и не удаляется. Перед
пересозданием контейнера сохраняйте домашние данные.
