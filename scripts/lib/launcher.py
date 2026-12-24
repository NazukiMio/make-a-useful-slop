"""Keep the existing MCP entry point. Delegate the entire stdio protocol to Runtime."""
import importlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
runtime = importlib.import_module('runtime_bridge').locate()
adapter = Path(os.path.abspath(__file__)).with_name('host_adapter.py')
server = runtime / 'studio/maus_mcp_server.py'
if not server.is_file():
    sys.exit('MAUS Runtime is missing. Reinstall the plugin with scripts/install-skill.sh from the release package.')
os.execv(sys.executable, [sys.executable, '-I', '-B', str(server), '--host-adapter', str(adapter), *sys.argv[1:]])
