<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 裁判与选手全解耦方案（待主开发分支落地）

## 一、目标与原则

- **已安装的 MAUS 插件 = 冻结态发布包（裁判）**：承载全部门禁脚本、校验器、三端 Hook 与 MAUS Studio，升级即统一切换裁判版本。
- **MakeAUsefulSlop 仓库自身 = 普通开发仓库（选手）**：与任何下游业务仓一样，直接由冻结态 MAUS 插件走标准 `/maus-onboarding` 开启保护与迭代。
- **彻底消除主仓特例豁免与目录混用**：不再存在「裁判脚本和产品源码共用同一目录」的结构隐患；普通用户与 CI 通过 release 发布包或已安装插件获取冻结态裁判。

## 二、当前未解耦的 3 个具体原因

1. **目录角色撞车**：
   - 主仓根目录 `.guardrails/` 既是打包与自测的产品源码（`scripts/install-skill.sh` 通过 `tar` 与 `diff -rq` 同步和比对；`tests/guardrail-selftest/run.sh` 通过 `cp -R` 跑自测），又是 `/maus-onboarding` 写入项目保护配置的落地目录。
   - `skills/make-a-useful-slop/procedures/bootstrap.md` 默认复用已有文件，导致在主仓初始化时会把正在开发的选手源码直接挂成 `pre-commit` 裁判，同时写 `profile` 会立刻破坏 `0 diff` 检查或污染发布包。
2. **裁判半解耦（脚本仍长在选手仓内）**：
   - Hook 与 Studio 在插件侧运行，但 `commit-gate.sh`、`verify.sh`、`lib.sh`、`ui-check.py`、`prompt-check.py` 等脚本被复制进目标仓 `.guardrails/` 执行。
   - `scripts/lib/policy.py` 将 `.guardrails` 列入 `CONFIG_DIRS`，导致在主仓修改门禁源码会触发人工确认拦截，且门禁源码改到一半有语法问题会直接卡死本仓自己的提交与验收。
3. **版本号校验绑死**：
   - `scripts/lib/handoff_core.py` 会比对插件 `VERSION` 与目标仓 `.guardrails/VERSION`。主仓开发分支提前将源码版本号升至 `v(N+1)` 时，正在担任裁判的 `v(N)` 冻结插件会误判目标仓门禁版本不一致并要求升级。

## 三、分阶段全解耦设计

### 阶段 1：前置隔离（主仓让出运行目录）

- 将分发给下游的门禁源码从根目录 `.guardrails/` 迁出到独立源码目录（建议 `src/guardrails/` 或 `guardrails/`）。
- 同步更新打包、测试与兜底路径引用：`scripts/install-skill.sh`、`tests/guardrail-selftest/run.sh`、`src/studio/maus_mcp_server.py`（版本兜底路径）、`.github/workflows/selftest.yml`、`skills/make-a-useful-slop/procedures/bootstrap.md` 与 `docs/maintainer/self-hosting*.md`。
- 清理 `scripts/lib/handoff_core.py` 中专门绕开 MAUS 源码仓的特判分支与注释。

### 阶段 2：核心全解耦（裁判 100% 收回冻结态插件 / 发布包，开发仓零裁判脚本）

- **冻结态插件 / 发布包（裁判侧）**：统一持有 `commit-gate.sh`、`verify.sh`、`lib.sh`、`comment-guard.py`、`prompt-check.py`、`ui-check.py`、`reseal.sh`、`verify-report.schema.json`、三端 Hook 与 MAUS Studio。
- **开发仓（选手侧，含 MAUS 主仓）**：只保存轻量声明配置（套餐 `profile`、可选 `prompt-budget`、`approved-suppressions.txt`、`linter-exceptions`、项目偏好 `preferences.json`，以及严格档封条），不再向业务仓复制 11 个裁判脚本。
- **升级与自举体验**：升级全局插件即切换裁判版本；主仓开发分支提前修改源码 `VERSION` 不影响冻结态裁判；主仓可直接通过 `/maus-onboarding` 启用标准档 + 前端设计与视觉检查 + 提示词预算检查。

## 四、带到主开发需拍板的 5 个关键决策

1. **配置目录统一与命名**：是否统一收口到 `.maus/`（与现有 `<repo>/.maus/preferences.json` 合并，放置 `.maus/profile` 等），还是继续保留 `.guardrails/profile`？
2. **Git Hook 如何调用冻结态裁判**：`.git/hooks/pre-commit`（或薄启动器）直接指向已安装插件 / CLI 路径，还是提供统一本机入口命令（如 `maus-gate`）？多客户端并存（Antigravity / Claude / Codex）时以哪份冻结包为准？
3. **CI 与无插件协作者方案（release 分发闭环）**：GitHub Actions 与未装插件的协作者如何运行 `verify` / `commit-gate`（例如 CI 拉取对应版本 release 压缩包或官方 Action；是否仍保留可选 `--vendored` 导出给离线仓）？
4. **配置是否入 git 的双模式**：默认入库（团队与 CI 共享、严格档支持封存）与可选本机私有模式（写入 `.git/info/exclude`，标准档允许 `commit-gate` 读取未入库工作区配置）如何配合？
5. **严格档防篡改封条边界与旧仓迁移**：脚本收回冻结插件后，`manifest.sha256` / `gate2.sha` 改为只封存项目配置、linter 配置与裁判版本约束（不再哈希 11 个脚本）；对仍保留旧 `.guardrails/` 脚本的仓库提供自动检测与平滑迁移提示。

## 五、主要改动文件清单

- **源码与打包**：`src/guardrails/`（迁出原 `.guardrails/`）、`scripts/install-skill.sh`、`skills/make-a-useful-slop/resources/`
- **门禁与校验**：`commit-gate.sh`、`verify.sh`、`lib.sh`、`reseal.sh`、`uninstall.sh`（支持 `--repo` 或外置脚本定位项目配置）
- **插件公共层与三端**：`scripts/lib/policy.py`、`scripts/lib/commit_guard.py`、`scripts/lib/handoff_core.py`、`scripts/antigravity-plugin/`（含 `mcp/maus_mcp_server.py` 与 Studio 项目页）、`scripts/claude-plugin/`、`scripts/codex-plugin/`
- **技能流程与文档**：`skills/make-a-useful-slop/procedures/bootstrap.md`、`skills/make-a-useful-slop/procedures/onboarding.md`、`docs/maintainer/self-hosting.md`、`docs/maintainer/self-hosting.zh-CN.md`、`README*`、`INSTALL.md`、`START*`
- **自测与 CI**：`tests/guardrail-selftest/run.sh`、`tests/guardrail-selftest/antigravity-plugin.py`、`tests/guardrail-selftest/claude-plugin.py`、`tests/guardrail-selftest/codex-plugin.py`、`tests/guardrail-selftest/mcp-studio.py`、`.github/workflows/selftest.yml`

## 六、验收标准

1. 用冻结态 MAUS 插件对 MakeAUsefulSlop 主仓直接运行 `/maus-onboarding`（标准档 + 前端设计与视觉检查 + 提示词预算检查）成功，且不污染打包产物。
2. 主仓修改门禁源码、提前升级源码 `VERSION` 时，不被冻结态 `v(N)` 插件误拦或误报版本不一致。
3. `bash scripts/install-skill.sh --check-sync` 与 `bash tests/guardrail-selftest/run.sh`（含三端插件与 Studio 测试）全部通过。
4. CI 与未装插件协作者可通过 release 发布包路径跑通 `verify`，且旧版 `.guardrails/` 仓库具备清晰的迁移提示。
