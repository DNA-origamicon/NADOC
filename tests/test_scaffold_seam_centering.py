from backend.core.scaffold_seam_centering import center_seams


def graph(nick_arm='A', nick_bp=0):
    directions = {'A': 'FORWARD', 'B': 'REVERSE', 'C': 'FORWARD', 'D': 'REVERSE'}

    def node(arm, bp):
        return arm, bp, directions[arm]

    edges = []
    for arm, direction in directions.items():
        for bp in range(20):
            edges.append((node(arm, bp), node(arm, bp + 1)) if direction == 'FORWARD'
                         else (node(arm, bp + 1), node(arm, bp)))
    edges += [(node('A', 20), node('B', 20)), (node('B', 0), node('A', 0)),
              (node('C', 20), node('D', 20)), (node('D', 0), node('C', 0))]
    selected = set(range(len(edges)))
    tail = node(nick_arm, nick_bp)
    head = node(nick_arm, nick_bp + (1 if directions[nick_arm] == 'FORWARD' else -1))
    selected.remove(edges.index((tail, head)))
    seams = []
    for bp in (3, 5, 9, 15):
        pair = [(node('C', bp), node('B', bp)), (node('B', bp + 1), node('C', bp + 1))]
        indices = [len(edges), len(edges) + 1]
        edges.extend(pair)
        seams.extend(indices)
        if bp == 3:
            selected.difference_update((edges.index((node('C', 3), node('C', 4))),
                                        edges.index((node('B', 4), node('B', 3)))))
            selected.update(indices)
    return edges, selected, seams, head, tail


def test_centers_at_nearest_admitted_pair_without_changing_coverage():
    edges, selected, seams, head, tail = graph()
    result, path = center_seams(edges, selected, seams, head, tail)
    assert sorted(edges[i][0][1] for i in result & set(seams)) == [9, 10]
    assert len(result) == len(selected)
    assert len(path) == len(set(path)) == 84
    assert path[0] == head and path[-1] == tail
    assert center_seams(edges, result, seams, head, tail) == (result, path)


def test_nick_blocks_crossing_without_displacing_the_midpoint():
    edges, selected, seams, head, tail = graph('B', 13)
    result, path = center_seams(edges, selected, seams, head, tail)
    assert sorted(edges[i][0][1] for i in result & set(seams)) == [9, 10]
    assert path[0] == head and path[-1] == tail
    assert len(path) == len(set(path)) == 84


def test_nick_before_midpoint_keeps_the_seam_on_its_original_side():
    edges, selected, seams, head, tail = graph('B', 8)
    result, path = center_seams(edges, selected, seams, head, tail)
    assert sorted(edges[i][0][1] for i in result & set(seams)) == [5, 6]
    assert len(path) == len(set(path)) == 84
