from fastmcp import FastMCP
from fastmcp.server import create_proxy
from fastmcp.server.providers.proxy import ProxyClient
from fastmcp.server.transforms import ToolTransform
from fastmcp.tools.tool_transform import ArgTransformConfig, ToolTransformConfig
from niagads.open_access_api.constants import EBI_OLS_MCP_URL


def add_ols_ontology_search(mcp: FastMCP) -> None:
    """Expose EBI-OLS search through the MCP server."""
    # FIXME: do not hard-code timeout; create config constant

    # elicitation handler = None set b/c EBI rejects the upstream initialization request because its
    # MCP implementation doesn’t recognize capabilities.elicitation.form. This failure causes LLMs to reject the tool.
    ols = create_proxy(
        ProxyClient(
            EBI_OLS_MCP_URL, mode="legacy", timeout=30, elicitation_handler=None
        )
    )
    ols.add_transform(
        ToolTransform(
            {
                "search": ToolTransformConfig(
                    name="searchOlsOntologies",
                    tags={"Service", "Ontology"},
                    title="Search EBI-OLS Ontologies",
                    description="Calls EBI-OLS MCP OpenAI compliant tool to search OLS for a query string.",
                ),
            }
        )
    )
    ols.enable(names={"searchOlsOntologies"}, only=True)
    mcp.mount(ols)
