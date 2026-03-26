from simrun.jobs.namelist import split_list


def test_single_item():
    assert split_list([1]) == {"": [1]}


def test_nd_array():
    assert split_list([1, 2, 3]) == {"": [1, 2, 3]}
    assert split_list([[1, 2, 3],[4, 5, 6]]) == {"": [1, 2, 3, 4, 5, 6]}
    assert split_list([[1, 2, 3],[4, 5, 6]]) == {"": [1, 2, 3, 4, 5, 6]}


def test_1d_array_with_none():
    assert split_list([1, None, 2, 3]) == {"": [1], "(3:4)": [2, 3]}
    assert split_list([1, None, 2, 3], start_index=0) == {"(1)": [1], "(3:4)": [2, 3]}

def test_2d_array():
