import pytest

from dimensa import UnitRegistry

np = pytest.importorskip("numpy")
# Older versions drop the units in series * unit
pd = pytest.importorskip("pandas", minversion="2.1")


@pytest.fixture
def reg():
    return UnitRegistry()


@pytest.fixture
def df():
    return pd.DataFrame({'dist': [10.0, 30.0], 'time': [2.0, 3.0]}, index=['a', 'b'])


def test_operations_keep_units_and_index(reg, df):
    for q in (df['dist'] * reg.km, reg.km * df['dist'], np.multiply(df['dist'], reg.km)):
        assert q._units == {'km': 1}
        pd.testing.assert_series_equal(q.value, df['dist'])

    speed = df['dist'] * reg.km / (df['time'] * reg.hr)
    assert speed._units == {'km': 1, 'hr': -1}
    result = speed.to('m/hr').value
    assert list(result.index) == ['a', 'b']
    assert list(result) == pytest.approx([5000, 10000])
    assert (1 / (df['time'] * reg.s))._units == {'s': -1}


def test_result_as_column(reg, df):
    df['dist_m'] = (df['dist'] * reg.km).to('m').value
    assert list(df['dist_m']) == [10000, 30000]


def test_addition_aligns_by_index(reg, df):
    reverse = df['dist'][::-1]
    total = df['dist'] * reg.km + reverse * reg.km
    assert total.value['a'] == 20
    with pytest.raises(TypeError):
        df['dist'] + 1 * reg.km


def test_comparisons_and_filtering(reg, df):
    dist = df['dist'] * reg.km
    far = dist > 20000 * reg.m
    assert isinstance(far, pd.Series)
    assert list(far) == [False, True]
    assert list(dist[far].value.index) == ['b']
    assert list(df[far].index) == ['b']
    assert list(dist == 10000 * reg.m) == [True, False]
    assert list(dist != 10000 * reg.m) == [False, True]
    assert list(dist <= 10000 * reg.m) == [True, False]
    with pytest.raises(ValueError):
        dist > 1 * reg.s


def test_reductions(reg, df):
    dist = df['dist'] * reg.km
    assert np.mean(dist) == 20 * reg.km
    assert np.sum(dist) == 40 * reg.km
    assert np.max(dist) == 30 * reg.km


def test_temperature(reg):
    t = pd.Series([10.0, 20.0]) * reg.degC
    assert list(t.to('K').value) == pytest.approx([283.15, 293.15])
    assert (t - 5 * reg.degC)._units == {'delta_degC': 1}


def test_missing_values(reg):
    q = pd.Series([1, None, 3], dtype='Int64') * reg.m
    result = q > 200 * reg.cm
    assert result[1] is pd.NA
    assert not result[0] and result[2]


def test_dataframe_and_index(reg, df):
    table = df * reg.km
    assert table._units == {'km': 1}
    assert list(table['dist'].to('m').value) == [10000, 30000]
    assert (pd.Index([1.0, 2.0]) * reg.m)._units == {'m': 1}


def test_text(reg, df):
    q = df['dist'] * reg.km
    assert str(q).endswith("\nUnits: km")
    assert "10.00" in f"{q:.2f}"
    assert f"{q:.2f}".endswith("\nUnits: km")


def test_series_of_quantity_objects_is_rejected(reg):
    objects = pd.Series([1 * reg.m, 200 * reg.cm])
    with pytest.raises(TypeError):
        objects * reg.s
    with pytest.raises(TypeError):
        objects == 1 * reg.m
