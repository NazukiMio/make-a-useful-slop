"""Text shown to people, as (Chinese, English) pairs. Text for models is English only and stays with its code.

Python: msg('code', name=value). Shell: messages.py code name=value ...
"""
import json
import os
import sys
from pathlib import Path


def config_dir():
    override = os.environ.get('MAUS_CONFIG_DIR', '').strip()
    if override and os.path.isabs(override):
        return Path(override)
    xdg = os.environ.get('XDG_CONFIG_HOME', '')
    return (Path(xdg) if os.path.isabs(xdg) else Path.home() / '.config') / 'make-a-useful-slop'


def read_prefs():
    try:
        path = config_dir() / 'prefs.json'
        if not path.is_file() or path.stat().st_size > 4096:
            return {}
        prefs = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, RuntimeError, ValueError, KeyError):
        return {}
    return prefs if isinstance(prefs, dict) else {}


def ui_lang():
    """The one language setting is `lang` in prefs.json: any zh tag is Chinese, everything else is English."""
    lang = read_prefs().get('lang')
    return 'zh' if isinstance(lang, str) and lang.lower().split('-')[0] == 'zh' else 'en'


def msg(code, **values):
    text = MESSAGES[code][0 if ui_lang() == 'zh' else 1]
    return text.format(**values) if values else text


def listed(names, limit=3):
    """A few file names, then how many more."""
    more = len(names) - limit
    shown = ('、' if ui_lang() == 'zh' else ', ').join(names[:limit])
    return shown + (msg('list.more', count=more) if more > 0 else '')


def sentences(*parts):
    return ('' if ui_lang() == 'zh' else ' ').join(part for part in parts if part)


MESSAGES = {
    # Shared terms
    'list.more': (' 等，另有 {count} 个文件', ' and {count} more'),
    'tier.explore': ('探索', 'Explore'),
    'tier.light': ('轻量', 'Light'),
    'tier.medium': ('标准', 'Standard'),
    'tier.heavy': ('严格', 'Strict'),
    'tier.custom': ('自定义', 'Custom'),

    # Permission dialogs and refusals
    'guard.no_verify': ('MakeAUsefulSlop 禁止使用 git commit --no-verify 绕过提交门禁。',
                        'MakeAUsefulSlop: `git commit --no-verify` is not allowed, because it skips the commit gate.'),
    'guard.short_no_verify': ('MakeAUsefulSlop 禁止使用 git commit -n/--no-verify 绕过提交门禁。',
                              'MakeAUsefulSlop: `git commit -n` (`--no-verify`) is not allowed, because it skips the commit gate.'),
    'guard.hooks_override': ('MakeAUsefulSlop 禁止在提交时通过 core.hooksPath 绕过提交门禁。',
                             'MakeAUsefulSlop: overriding core.hooksPath for a commit is not allowed, because it skips the commit gate.'),
    'guard.git_slow': ('MakeAUsefulSlop：git 太久没有回应，没法检查这次提交，先拦下。稍等一会儿，原样重试。',
                       'MakeAUsefulSlop: git took too long to answer, so this commit could not be checked. Wait a moment, then retry the same command.'),
    'guard.hooks_config': (('MakeAUsefulSlop 禁止改写或取消 core.hooksPath，否则之后的提交会静默跳过门禁。'
                           '如需撤销接入，请用户按 bootstrap.md 的「撤销接入」执行。'),
                           ('MakeAUsefulSlop: changing or unsetting core.hooksPath is not allowed, because later commits would '
                           'silently skip the gate. To remove MAUS from this repository, use `maus-gate uninstall`.')),
    'guard.uninstall': ('MakeAUsefulSlop：这条命令会撤销本仓门禁接入（清理 .maus/.guardrails 门禁配置与 Git 钩子挂载），需要用户确认。',
                        ('MakeAUsefulSlop: this command removes the gate from this repository (its .maus/.guardrails settings and '
                        'Git hook), so the user must confirm it.')),
    'guard.reseal': (('MakeAUsefulSlop：重新锁定门禁设置只能由用户在自己的终端里运行 `maus-gate reseal`，AI 不能代劳；'
                     'AI 可以先运行 `maus-gate reseal --dry-run`，把变动的文件列给用户看。'),
                     ('MakeAUsefulSlop: only the user can re-lock the gate settings, by running `maus-gate reseal` in their own '
                     'terminal. The agent may run `maus-gate reseal --dry-run` to list the changed files.')),
    'guard.frozen': (('MakeAUsefulSlop：{rel} 已为长跑冻结（验证器或测试），不能改。确需修改，请用户在自己的终端运行 '
                     '`maus-gate thaw` 解冻。'),
                     ('MakeAUsefulSlop: {rel} is a verifier or test frozen for a long run and cannot be changed. If it must '
                     'change, the user runs `maus-gate thaw` in their own terminal.')),
    'guard.read_deferred': ('MakeAUsefulSlop：{rel} 是搁置的计划外想法，用户确认后再读。',
                            'MakeAUsefulSlop: {rel} holds ideas set aside from the plan; the user must confirm before it is read.'),
    'guard.edit_config': ('MakeAUsefulSlop：{rel} 属于门禁或检查配置（含套餐模块），改动要人类确认。',
                          'MakeAUsefulSlop: {rel} is a gate or check setting; the user must confirm changes to it.'),
    'guard.read_secret': (('MakeAUsefulSlop：{rel} 可能含密钥，读到的内容会进入对话。只想知道有哪些变量，用 `cut -s -d= -f1 {rel}` '
                          '或看 `.env.example`；确实要看值，先说明原因并等用户确认。'),
                          ('MakeAUsefulSlop: {rel} may hold secrets, and what is read enters the conversation. To see only the '
                          'variable names, use `cut -s -d= -f1 {rel}` or `.env.example`. If the values are needed, say why and '
                          'wait for the user to confirm.')),
    'guard.no_dialog': ('当前客户端不能弹窗确认：请用户在自己的终端里运行 `maus-gate grant {scope}`（1 小时内有效），再重试。',
                        ('This client cannot show a confirmation: the user runs `maus-gate grant {scope}` in their own terminal '
                        '(valid for 1 hour), then the agent retries.')),
    'guard.grant_by_human': ('MakeAUsefulSlop：`maus-gate grant` 只能由用户在自己的终端里运行，AI 不能替用户授权。',
                             ('MakeAUsefulSlop: only the user can run `maus-gate grant`, in their own terminal; an agent cannot '
                             'grant itself permission.')),
    'guard.freeze_by_human': (('MakeAUsefulSlop：`maus-gate freeze` / `thaw` 只能由用户在自己的终端里运行；'
                              '查看状态用 `maus-gate freeze --status`。'),
                              ('MakeAUsefulSlop: only the user can run `maus-gate freeze` / `thaw`, in their own terminal; to see '
                              'the state, use `maus-gate freeze --status`.')),

    # End-of-turn delivery check
    'turn.line': ('MakeAUsefulSlop：{text}', 'MakeAUsefulSlop: {text}'),
    'turn.markdown': ('> **MakeAUsefulSlop 交付检查**：{text}', '> **MakeAUsefulSlop delivery check**: {text}'),
    'turn.pass': ('交付核对通过：已提交，验证报告对应当前提交。',
                  'Delivery check passed: committed, and the verification report matches this commit.'),
    'turn.fail': ('交付核对没通过：{reason}', 'Delivery check failed: {reason}'),
    'turn.no_review': ('没有本提交的审稿记录（{file}）。', 'This commit has no review record ({file}).'),
    'turn.unreadable': ('无法读取或检查本轮交付证据。', 'The delivery evidence for this turn could not be read or checked.'),
    'turn.policy': ('当前仓库的 .maus/policy.json 缺失、无效，或还是旧配置没迁移。',
                    '.maus/policy.json is missing, invalid, or still in the old format.'),
    'turn.git_status': ('无法读取 Git 工作区状态。', 'The Git working tree could not be read.'),
    'turn.ready': ('检查都通过了，可以提交：还有 {count} 个文件没提交。',
                   'All checks passed, ready to commit: {count} files not committed yet.'),
    'turn.no_review_yet': ('这些改动没有审稿记录（{file}）。', 'These changes have no review record ({file}).'),
    'turn.changed': ('上次检查之后又改了 {files}。', 'Changed since the last check: {files}.'),
    'turn.sealed_commit': ('这个项目封存过检查规则，提交后要再跑一次 maus-gate verify。',
                           'This project seals its check rules, so run maus-gate verify once more after the commit.'),
    'turn.no_commit': ('仓库还没有第一个提交，检查没有可以对照的起点。',
                       'The repository has no first commit yet, so the checks have nothing to compare with.'),
    'turn.report_missing': ('缺少 {file}。', '{file} is missing.'),
    'turn.report_not_file': ('{file} 不是仓库内的普通文件。', '{file} is not a regular file inside the repository.'),
    'turn.report_too_big': ('{file} 超出了检查大小。', '{file} is too large to check.'),
    'turn.report_schema': ('{file} 不符合 schema {version} 报告格式。', '{file} does not follow report schema {version}.'),
    'turn.report_old': ('上次检查之后代码又改了。', 'The code changed after the last check.'),
    'turn.report_level': ('验证报告与当前护栏档位不一致。', 'The verification report was made for a different check level.'),
    'turn.no_checks': ('没有声明检查命令：在 artifacts/brief.json 写 proof，或请用户在 .maus/policy.json 写 verify。',
                       ('No check command is declared: add `proof` to artifacts/brief.json, or ask the user to add `verify` to '
                       '.maus/policy.json.')),
    'turn.check_failed': ('检查命令没通过：{command}。', 'A check command failed: {command}.'),
    'turn.checks_failed': ('检查命令没通过：{command} 等 {count} 条。', '{count} check commands failed, starting with: {command}.'),
    'turn.not_passed': ('护栏验证没通过。', 'Verification did not pass.'),
    'turn.gate_older': ('已安装插件门禁版本 {ours} 低于仓库要求版本 {need}，请先升级 MAUS 插件后重跑 maus-gate verify。',
                        ('The installed gate {ours} is older than the {need} this repository needs. Upgrade the MAUS plugin, '
                        'then run maus-gate verify again.')),
    'turn.gate_differs': (('仓库门禁版本 {theirs} 与插件版本 {ours} 不一致，可运行 /maus-upgrade（或 maus-gate migrate）'
                          '一键升级到外置裁判与 .maus/ 配置。'),
                          ('The repository gate {theirs} differs from the plugin gate {ours}. Run /maus-upgrade (or maus-gate '
                          'migrate) to move to the shared gate and .maus/ settings.')),

    # Commands only a person runs, in their own terminal
    'gate.grant_terminal': ('请你自己在终端里运行；AI 不能替你授权。',
                            'Run this yourself in a terminal; an agent cannot grant on your behalf.'),
    'gate.freeze_terminal': ('请你自己在终端里运行；AI 不能冻结或解冻自己的验证器。',
                             'Run this yourself in a terminal; an agent cannot freeze or thaw its own verifier.'),
    'gate.revoked': ('[maus-gate] 已撤销本仓库的全部授权。', '[maus-gate] All grants for this repository revoked.'),
    'gate.granted': ('[maus-gate] 已授权 {scope}，只对本仓库有效，到 {until} 为止。',
                     "[maus-gate] Granted '{scope}' for this repository until {until}."),
    'gate.frozen': ('[maus-gate] 已冻结 {count} 个文件。运行 `maus-gate thaw` 之前，改它们会被拒绝。',
                    '[maus-gate] Frozen {count} file(s). Edits to them are refused until you run `maus-gate thaw`.'),
    'gate.thawed': ('[maus-gate] 已解冻，验证器文件可以改了。', '[maus-gate] Thawed: verifier files can be edited again.'),
    'reseal.already': ('[reseal] 已经锁定过，之后没有变动。', '[reseal] Already sealed; nothing changed since the last seal.'),
    'reseal.first': ('[reseal] 首次锁定：当前的门禁与 linter 配置会成为可信基线。',
                     '[reseal] First seal: the current guardrail and linter config become the trusted baseline.'),
    'reseal.committed': ('[reseal] 上次锁定之后提交过的改动：\n{files}', '[reseal] Committed since the last seal:\n{files}'),
    'reseal.pending': ('[reseal] 还没提交的改动（会随这次锁定一起提交）：\n{files}',
                       '[reseal] Not yet committed (will be committed with the seal):\n{files}'),
    'reseal.gate_version': ('[reseal] 门禁版本要求：{file} -> {version}', '[reseal] Gate version constraint: {file} -> {version}'),
    'reseal.baseline': ('[reseal] 检查起点：{old} -> {new}', '[reseal] Audit baseline: {old} -> {new}'),
    'reseal.baseline_gone': ('[reseal] 检查起点 {old} 已不在这个分支的历史里（可能 rebase 或 squash 过），会移到 {new}。',
                             "[reseal] Audit baseline {old} is no longer in this branch's history (rebase or squash?); it moves to {new}."),
    'reseal.baseline_edited': ('[reseal] 警告：上次锁定之后，检查起点 {file} 被改过（{old} -> {new}）。同意的话，交付检查会从新的起点算起。',
                               ('[reseal] WARNING: the audit baseline {file} was edited since the last seal ({old} -> {new}). '
                               'Approving moves where delivery checks start looking.')),
    'reseal.seal_gone': ('[reseal] 上次锁定的 {old} 已不在这个分支的历史里，所有门禁文件会重新建立基线。',
                         "[reseal] The last seal {old} is no longer in this branch's history; every guardrail file is re-baselined."),
    'reseal.detached': ('[reseal] 注意：HEAD 处于游离状态，锁定产生的提交不属于任何分支。',
                        '[reseal] Note: HEAD is detached; the seal commits will not be on any branch.'),
    'reseal.dry_run': ('[dry-run] 什么都没写入。去掉 --dry-run 运行，会提交并锁定以上改动（最多 2 个提交）。',
                       '[dry-run] Nothing written. Running without --dry-run commits the changes above and seals them (2 commits at most).'),
    'reseal.terminal': ('[reseal] 什么都没写入。重新锁定等于认可以上设置，请你在自己的终端里运行 `maus-gate reseal`；AI 不能代劳。',
                        ("[reseal] Nothing written. Resealing accepts the settings above as trusted, so run 'maus-gate reseal' "
                        'yourself in your own terminal; an agent cannot do it for you.')),
    'reseal.staged': ('[reseal] 暂存区里还有其他文件。先提交或取消暂存，让这次提交只含门禁改动：\n{files}',
                      ('[reseal] Other files are staged. Commit or unstage them first, so the reseal commit holds only guardrail '
                      'changes:\n{files}')),
    'reseal.rejected': ('[reseal] 提交门禁拒绝了这次改动；没有锁定，锁定文件已还原，你的改动还在工作区。修好上面的问题再运行一次。',
                        ('[reseal] The commit gate rejected the guardrail change; nothing was sealed and the seal files are '
                        'restored. Your edits are still in the working tree. Fix the reported issue and rerun.')),
    'reseal.seal_rejected': ('[reseal] 锁定提交被拒绝（见上），锁定文件已还原。',
                             '[reseal] The seal commit was rejected (see above); the seal files are restored.'),
    'reseal.done': ('[reseal] 已锁定在 {at}；锁定提交为 {commit}。', '[reseal] Sealed at {at}; seal committed as {commit}.'),

    # Side pane
    'pane.only_pane': ('只有 MAUS 侧栏能用这个工具。', 'Only the MAUS side pane can use this tool.'),
    'pane.web_failed': ('网页版启动失败。', 'The browser page could not be started.'),
    'pane.unknown_action': ('未知操作：{action}', 'Unknown action: {action}'),

    # Structure check
    'structure.note': ('只看代码里的 import；看不到共用数据库表、全局状态、依赖注入、动态加载与模板字符串 require。',
                       ('Reads only imports in code; it cannot see shared database tables, global state, dependency injection, '
                       'dynamic loading or template-string requires.')),
    'structure.features': ('功能—模块表', 'feature-module table'),
    'structure.dirs': ('模块—目录表', 'module-directory table'),
    'structure.shared': ('（共用）', '(shared)'),
    'structure.no_features': ('02-arch.md 里没有功能—模块表（表头要有「主模块」）。',
                              '02-arch.md has no feature-module table (its header needs a "Primary module" column).'),
    'structure.no_dirs': ('02-arch.md 里没有模块—目录表（表头要有「模块 | 目录」）。',
                          '02-arch.md has no module-directory table (its header needs "Module | Directory").'),
    'structure.many_tables': ('02-arch.md 里有 {count} 张{label}，只保留一张。',
                              '02-arch.md has {count} copies of the {label}; keep one.'),
    'structure.empty': ('功能—模块表是空的。', 'The feature-module table is empty.'),
    'structure.too_many': ('功能—模块表有 {count} 行，最多 {limit} 行；请合并相近的功能。',
                           'The feature-module table has {count} rows, at most {limit} are allowed; merge similar features.'),
    'structure.feature_row': ('功能—模块表这一行缺功能或主模块：{row}',
                              'This feature-module row lacks a feature or a primary module: {row}'),
    'structure.primary_twice': ('模块「{module}」同时是「{first}」和「{second}」的主模块；每个模块只能当一个功能的主模块。',
                                ('Module "{module}" is the primary module of both "{first}" and "{second}"; a module can be '
                                'primary for only one feature.')),
    'structure.dir_row': ('模块—目录表这一行缺模块名：{row}', 'This module-directory row has no module name: {row}'),
    'structure.dir_path': ('目录「{path}」要写成仓库相对路径（不带 ./、..、开头的 /）。',
                           'Write directory "{path}" as a repository-relative path (no ./, .. or leading /).'),
    'structure.uses_itself': ('模块「{module}」的「也会用到」里写了它自己。', 'Module "{module}" lists itself under "also uses".'),
    'structure.uses_unknown': ('「{feature}」也会用到的「{module}」不是表里任何功能的主模块。',
                               '"{feature}" also uses "{module}", which is not the primary module of any feature in the table.'),
    'structure.dir_unknown': ('模块「{module}」在模块—目录表里，却不是任何功能的主模块；共用目录请写成「（共用）」一行。',
                              ('Module "{module}" is in the module-directory table but is not the primary module of any feature; '
                              'put shared directories in one "(shared)" row.')),
    'structure.no_dir': ('模块「{module}」没有在模块—目录表里写目录。', 'Module "{module}" has no directory in the module-directory table.'),
    'structure.unreadable': ('无法读取 {name}：{error}', 'Cannot read {name}: {error}'),
    'structure.unreadable_file': ('(无法读取：{error})', '(cannot read: {error})'),
    'structure.syntax_error': ('(语法错误，无法解析)', '(syntax error, cannot be parsed)'),
    'structure.relative': ('{name} 请使用仓库相对路径：{line}', '{name} needs repository-relative paths: {line}'),
    'structure.via': ('（经由 {path}）', ' (via {path})'),
    'structure.not_found': ('找不到 {path}。', '{path} was not found.'),
    'prompt.method': (('T(v) 与传递加载 T_eff(v) 是静态上下文体积代理指标，'
                      '不等同于真实模型的遵循信息量 I = -log2(P)；跨文件语义冲突仍需实测与审稿复核。'),
                      ('T(v) and the transitive load T_eff(v) are static proxies for context size, not the information a model '
                      'actually follows, I = -log2(P). Conflicts in meaning between files still need real runs and a review.')),
    'issue.empty': ('请先写一句遇到了什么问题。', 'Describe the problem in a sentence first.'),

    # Saved preferences and portable profile
    'prefs.label': ('个人偏好', 'preferences'),
    'prefs.reframe_object': ('意图转译设置必须是对象。', 'The Reframe setting must be an object.'),
    'prefs.reframe_unknown': ('意图转译设置含未知字段。', 'The Reframe setting has unknown fields.'),
    'prefs.reframe_bool': ('意图转译开关必须是布尔值。', 'The Reframe switch must be true or false.'),
    'prefs.reframe_show': ('意图转译的 show 只能是 {options}。', 'Reframe `show` must be one of {options}.'),
    'prefs.memory_object': ('记忆后端配置必须是对象。', 'The memory provider setting must be an object.'),
    'prefs.memory_forbidden': ('禁止在记忆后端配置中保存敏感或会话控制字段: {keys}',
                               'The memory provider setting must not hold secrets or session-control fields: {keys}'),
    'prefs.memory_mode': ('记忆后端模式仅支持 builtin 或 external。', 'The memory provider mode must be builtin or external.'),
    'prefs.memory_id_string': ('记忆工具 ID 必须是字符串。', 'The memory tool ID must be a string.'),
    'prefs.memory_id_needed': ('外接记忆插件需要先选择或登记一个有效的记忆工具 ID。',
                               'Choose or register a memory tool before using an external memory provider.'),
    'prefs.memory_id_invalid': ('非法的记忆工具 ID。', 'The memory tool ID is invalid.'),
    'prefs.memory_name_string': ('记忆工具名称必须是字符串。', 'The memory tool name must be a string.'),
    'prefs.session_keys': ('禁止在{label}中持久化会话中断字段: {keys}', 'Session-control fields cannot be saved in {label}: {keys}'),
    'prefs.secret_keys': ('禁止在{label}中保存密钥或凭据字段: {keys}', 'Secrets or credentials cannot be saved in {label}: {keys}'),
    'prefs.tags_array': ('条目 "{id}" 的 tags 必须是数组。', 'The tags of "{id}" must be an array.'),
    'prefs.tag_string': ('条目 "{id}" 的标签必须是字符串。', 'Every tag of "{id}" must be a string.'),
    'prefs.tag_invalid': ('条目 "{id}" 的标签 "{tag}" 格式无效（仅允许小写字母、数字、- 和 _）。',
                          'Tag "{tag}" of "{id}" is invalid (only lowercase letters, digits, - and _).'),
    'prefs.scale_invalid': ('条目 "{id}" 的适用量级 "{scale}" 无效（允许 any/light/standard/strict）。',
                            'Scale "{scale}" of "{id}" is invalid (use any/light/standard/strict).'),
    'prefs.rules_array': ('个人偏好规则必须是数组。', 'Preference rules must be an array.'),
    'prefs.rules_limit': ('个人偏好规则最多保存 40 条。', 'At most 40 preference rules can be saved.'),
    'prefs.rule_object': ('每条个人偏好规则必须是对象。', 'Every preference rule must be an object.'),
    'prefs.rule_id': ('非法的偏好规则 ID "{id}"（仅允许小写字母、数字和连字符）。',
                      'Rule ID "{id}" is invalid (only lowercase letters, digits and hyphens).'),
    'prefs.rule_twice': ('重复的偏好规则 ID "{id}"。', 'Rule ID "{id}" is used twice.'),
    'prefs.trigger': ('无效的检查阶段 "{trigger}"（允许 report/ui/code/scope）。',
                      'Check stage "{trigger}" is invalid (use report/ui/code/scope).'),
    'prefs.rule_empty': ('规则 "{id}" 缺少具体规则说明。', 'Rule "{id}" has no text.'),
    'prefs.rule_note': ('规则 "{id}" 的补充说明必须是字符串。', 'The note of rule "{id}" must be a string.'),
    'prefs.rule_action': ('规则 "{id}" 只支持 action=auto_precheck_rework。', 'Rule "{id}" supports only action=auto_precheck_rework.'),
    'prefs.rule_enabled': ('规则 "{id}" 的 enabled 必须是布尔值。', '`enabled` of rule "{id}" must be true or false.'),
    'prefs.rule_source': ('规则 "{id}" 的 source 无效。', 'The source of rule "{id}" is invalid.'),
    'prefs.symlink': ('拒绝写入符号链接配置文件。', 'The settings file is a symlink, so nothing was written.'),
    'prefs.damaged': ('{file} 已损坏，这次没有保存。请先修好或移走它。', '{file} is damaged, so nothing was saved. Fix or move it first.'),
    'prefs.project_path': ('项目路径无效或包含不安全的符号链接，无法写入项目偏好。',
                           'The project path is invalid or contains an unsafe symlink, so project preferences cannot be saved.'),
    'prefs.this_project': ('当前项目', 'this project'),
    'prefs.delete_which': ('请指定要删除的偏好规则 ID。', 'Say which rule ID to delete.'),
    'prefs.not_in_project': ('未在当前项目中找到偏好规则 "{id}"。', 'Rule "{id}" was not found in this project.'),
    'prefs.not_in_global': ('未在全局偏好中找到规则 "{id}"。', 'Rule "{id}" was not found in the global preferences.'),
    'bundle.secret_field': ('禁止导出或导入包含敏感密钥字段 "{path}" 的配置包。',
                            'A profile with the secret field "{path}" cannot be exported or imported.'),
    'bundle.session_field': ('禁止导出或导入会话中断控制字段 "{path}"。', 'The session-control field "{path}" cannot be exported or imported.'),
    'bundle.secret_value': ('检测到疑似真实密钥或私钥内容（位于 "{path}"），已拦截以防泄露。',
                            'Stopped to prevent a leak: "{path}" looks like a real key or private key.'),
    'bundle.prefs_object': ('prefs 必须是对象。', 'prefs must be an object.'),
    'bundle.prefs_report': ('prefs.report 仅支持 plain / balanced / technical。', 'prefs.report must be plain, balanced or technical.'),
    'bundle.prefs_ask': ('prefs.ask 仅支持 brief / thorough。', 'prefs.ask must be brief or thorough.'),
    'bundle.pack_object': ('风格卡条目必须是对象。', 'Every style card must be an object.'),
    'bundle.pack_id': ('非法的风格卡 ID "{id}"。', 'Style card ID "{id}" is invalid.'),
    'bundle.pack_name': ('风格卡 "{id}" 缺少有效的 manifest.name。', 'Style card "{id}" has no valid manifest.name.'),
    'bundle.pack_css': ('风格卡 "{id}" 的 theme.css 缺失或包含不安全脚本。', 'theme.css of style card "{id}" is missing or contains unsafe script.'),
    'bundle.pack_error': ('风格卡 "{id}": {error}', 'Style card "{id}": {error}'),
    'bundle.pack_string': ('风格卡 "{id}" 的 {field} 必须是字符串。', '{field} of style card "{id}" must be a string.'),
    'bundle.too_big': ('配置包体积超过 2 MiB 上限。', 'The profile is larger than 2 MiB.'),
    'bundle.bad_json': ('配置包 JSON 解析失败: {error}', 'The profile is not valid JSON: {error}'),
    'bundle.bad_type': ('配置包必须是 JSON 字符串或对象。', 'The profile must be a JSON string or an object.'),
    'bundle.bad_schema': ('不支持的配置包格式（需要 schema={schema}）。', 'Unsupported profile format (schema={schema} is needed).'),
    'bundle.habits_object': ('habits 节点必须是对象。', 'habits must be an object.'),
    'bundle.packs_array': ('personal_packs 必须是数组且最多 {limit} 套。', 'personal_packs must be an array of at most {limit} cards.'),
    'bundle.mode': ('导入模式仅支持 merge 或 overwrite。', 'The import mode must be merge or overwrite.'),
    'bundle.symlink_path': ('拒绝写入符号链接路径: {path}', '{path} is a symlink, so nothing was written.'),
    'bundle.too_many_rules': ('合并后全局原则超过 40 条上限，请精简后再导入。',
                              'Merging would exceed 40 global rules; remove some before importing.'),
    'bundle.symlink_profile': ('拒绝写入符号链接 profile.json。', 'profile.json is a symlink, so nothing was written.'),
    'bundle.symlink_pack': ('风格卡目录 {id} 为符号链接，已拒绝写入。', 'Style card folder {id} is a symlink, so nothing was written.'),
    'bundle.symlink_export': ('拒绝写入符号链接导出目标。', 'The export target is a symlink, so nothing was written.'),
    'bundle.import_missing': ('导入文件不存在或为不安全的符号链接。', 'The import file does not exist or is an unsafe symlink.'),

    # Offline draft board
    'board.all': ('全部', 'All'),
    'board.light': ('浅色', 'Light'),
    'board.dark': ('深色', 'Dark'),
    'board.wide': ('宽屏', 'Wide'),
    'board.annotate': ('圈选批注模式', 'Annotate'),
    'board.list': ('批注清单', 'Annotations'),
    'board.new': ('新增批注', 'New annotation'),
    'board.edit': ('编辑批注', 'Edit annotation'),
    'board.at': ('位置', 'Position'),
    'board.like': ('喜欢', 'Like'),
    'board.tweak': ('调整', 'Adjust'),
    'board.blend': ('跨稿融合', 'Blend'),
    'board.meh': ('一般', 'So-so'),
    'board.placeholder': ('输入说明', 'Add a note'),
    'board.delete': ('删除', 'Delete'),
    'board.cancel': ('取消', 'Cancel'),
    'board.save': ('保存', 'Save'),
    'board.close': ('关闭', 'Close'),
    'board.clear': ('清空', 'Clear all'),
    'board.copy': ('复制 Markdown', 'Copy Markdown'),
    'board.export_title': ('初稿圈选批注与融合修改单', 'Draft annotations and blend requests'),
    'board.blend_with': ('融合对象：', 'blend with: '),
    'board.no_note': ('无说明', 'no note'),
    'board.empty': ('暂无批注。', 'No annotations yet.'),
}


if __name__ == '__main__':
    print(msg(sys.argv[1], **dict(pair.split('=', 1) for pair in sys.argv[2:])))
