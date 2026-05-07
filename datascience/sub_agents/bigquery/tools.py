from google.cloud import bigquery
from typing import List, Dict

def run_bq_query(sql: str, project_id: str = "agents-adk-3137214125", limit: int = 200) -> List[Dict]:
    client = bigquery.Client(project=project_id)
    query_job = client.query(sql)
    results = query_job.result()
    return [dict(row) for i, row in enumerate(results) if i < limit]




# Async wrapper for agent
async def execute_sql(query: str, tool_context: dict):
    """
    Executes a SQL query in BigQuery, updates tool_context with results,
    and returns structured output.

    Args:
        query: The SQL query string to execute.
        tool_context: Dictionary holding shared agent state.

    Returns:
        Dict with NL query, SQL query, and retrieved data.
        
    """
    print(f"SQL EXECUTOR RAN ************************************ with query {query}")
    # Run the query against BigQuery
    data = run_bq_query(query)

    # Prepare structured result
    result = {
        "sql_query": query,
        "data": data,
    }

    # Update shared tool_context state
    
    tool_context.state["db_data"] = data

    return result
