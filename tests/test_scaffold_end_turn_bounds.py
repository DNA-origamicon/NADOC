"""End-turn classification must remain true after optional material is chosen."""
from backend.core.scaffold_end_turn_bounds import constrain_end_turns


def test_end_turn_forbids_farther_material_on_both_arms_but_retains_paired_seams():
    a = ('a', 98, 'FORWARD'); b = ('b', 98, 'REVERSE')
    edges = [(a,b), (('a',50,'FORWARD'),('b',50,'REVERSE'))]
    incoming = {
        ('a',97,'FORWARD'): [2], ('a',99,'FORWARD'): [3,4],
        ('b',98,'REVERSE'): [0], ('b',101,'REVERSE'): [5],
        ('c',120,'FORWARD'): [6],
    }
    rows=[]
    constrain_end_turns(edges, {'end':(0,True),'seam':(1,False)},
                       {('a','FORWARD'):[0,95],('b','REVERSE'):[0,95]},incoming,
                       lambda coefficients,lo,hi: rows.append((coefficients,lo,hi)))
    assert rows == [({0:1,3:1,4:1},0,1),({0:1,5:1},0,1)]
    # Selecting the end turn admits either inward occupancy or an empty outer
    # extension; selecting it together with any farther site is infeasible.
    for values, valid in [({0:1,2:1},True),({0:0,3:1,5:1},True),({0:1,4:1},False)]:
        assert all(lo <= sum(values.get(k,0)*v for k,v in row.items()) <= hi
                   for row,lo,hi in rows) == valid


def test_near_end_turn_protects_lower_indices_independent_of_direction():
    edges=[(('a',-3,'REVERSE'),('b',-3,'FORWARD'))]
    rows=[]
    constrain_end_turns(edges,{'end':(0,True)},
        {('a','REVERSE'):[0,95],('b','FORWARD'):[0,95]},
        {('a',-4,'REVERSE'):[1],('a',-2,'REVERSE'):[2],('b',-5,'FORWARD'):[3]},
        lambda coefficients,lo,hi:rows.append(coefficients))
    assert rows==[{0:1,1:1},{0:1,3:1}]
