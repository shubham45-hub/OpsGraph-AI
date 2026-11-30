from graph.workflow import incident_graph

graph_structure = incident_graph.get_graph()

mermaid_code = graph_structure.draw_mermaid()

print(mermaid_code)