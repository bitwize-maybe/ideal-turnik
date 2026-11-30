# Инициализация пользовательского Hermes root

Feature v3 требует `hermes` v2, уже установленный при сборке этого образа или
его tooling base. Приложение, PM tools и dependency generations находятся
в `/opt/hermes`; эта Feature не скачивает installer, не устанавливает приложения
и не использует loopback proxy.

`username` по умолчанию равен `atlas` и должен совпадать с владельцем установки
в образе. Необязательные `version` и `installerSha256` только проверяют pins образа,
если заданы; пустые значения наследуют pins без отдельной установки.

Helpers устанавливаются в `/usr/local/libexec/devcontainer/features/hermes-home/`.
Feature регистрирует `30-hermes-home.sh` в create-диспетчере и `25-hermes-home.sh`
в start-диспетчере: после trust, до dotfiles и gateway. Потребитель явно выбирает
`consumer/runtime-hooks` и вызывает диспетчеры из devcontainer.json.
Lifecycle-деклараций и неявного подключения других Features нет.

Lifecycle-хук создаёт ссылки `tools` и `installs` из upstream Hermes root на
соответствующие каталоги в `/opt/hermes`. Он также создаёт отсутствующие каталоги
пользовательского состояния и начальные config.yaml/.env/skills из defaults образа.
Существующие defaults не перезаписываются. Credentials, sessions, memories и
gateway state остаются в HOME; `HERMES_HOME` не перенаправляется в `/opt`.

Реальные каталоги tools/installs, неправильные ссылки и home-local команды,
скрывающие image-installed Hermes, приводят к ошибке без замены содержимого.
Автоматическая миграция прежней установки не выполняется. Для перехода сначала
сохраните данные и отдельно согласуйте перенос. Не удаляйте домашний том.

Права установки должны соответствовать runtime UID. Несовпадение пользователя
или UID mapping не исправляется рекурсивным chown. Подробнее:
[`hermes/README.md`](../../hermes/README.md).
