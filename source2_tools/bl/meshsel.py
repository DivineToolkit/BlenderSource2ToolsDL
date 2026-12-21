"""Object-mode mesh selection that is safe on every supported Blender version."""
from __future__ import annotations


def set_selection(me, verts, edges, faces):
    """Replace the selection of ``me`` with three per-element bool lists (vertices, edges, faces)."""
    # Blender 5.0 can list .select_edge without storage and crashes writing MeshEdge.select; a fresh layer is safe.
    a = me.attributes.get(".select_edge")
    if a is not None:
        me.attributes.remove(a)
    try:
        me.attributes.new(".select_edge", "BOOLEAN", "EDGE")
    except RuntimeError:
        pass
    me.vertices.foreach_set("select", verts)
    me.edges.foreach_set("select", edges)
    me.polygons.foreach_set("select", faces)
    me.update()


def flushed_edges(me, verts):
    """Edge selection implied by a vertex selection (both ends selected)."""
    return [verts[e.vertices[0]] and verts[e.vertices[1]] for e in me.edges]
