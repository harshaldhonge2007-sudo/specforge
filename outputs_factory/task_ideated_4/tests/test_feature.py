import pytest


def test_coercion_pipeline_class_exists():  # R1
    import click.types

    assert hasattr(click.types, "CoercionPipeline")
    pipeline = click.types.CoercionPipeline()
    assert pipeline is not None


def test_param_type_add_validator_chaining():  # R2
    import click

    param_type = click.INT
    res = param_type.add_validator(lambda v: v)
    assert res is param_type


def test_convert_runs_validators_in_order():  # R3
    import click

    class CustomType(click.ParamType):
        name = "custom"

    pt = CustomType()
    pt.add_validator(lambda v: v * 2)
    pt.add_validator(lambda v: v + 3)

    result = pt.convert(5, None, None)
    # (5 * 2) + 3 = 13
    assert result == 13


def test_flexible_signatures_support():  # R4
    import click

    class CustomType(click.ParamType):
        name = "custom"

    pt = CustomType()
    # 1-arg
    pt.add_validator(lambda v: v + 1)
    # 2-arg
    pt.add_validator(lambda v, p: v + 10)
    # 3-arg
    pt.add_validator(lambda v, p, c: v + 100)

    result = pt.convert(1, None, None)
    # 1 + 1 = 2 -> + 10 = 12 -> + 100 = 112
    assert result == 112


def test_exceptions_wrapping():  # R5
    import click

    class CustomType(click.ParamType):
        name = "custom"

    pt1 = CustomType()
    pt1.add_validator(lambda v: int(v))  # raises ValueError if invalid string

    with pytest.raises(click.BadParameter):
        pt1.convert("not-an-int", None, None)

    pt2 = CustomType()
    pt2.add_validator(lambda v: str(v)[0])  # raises TypeError on certain operations if misused, or we can raise directly:
    pt2.add_validator(lambda v: v.nonexistent())  # raises AttributeError -> or let's test explicit ValueError/TypeError

    pt3 = CustomType()
    pt3.add_validator(lambda v: float("abc"))  # raises ValueError

    with pytest.raises(click.BadParameter):
        pt3.convert(1, None, None)


def test_pipeline_on_standard_types():  # R6
    import click

    choice_type = click.Choice(["a", "b"])
    choice_type.add_validator(lambda v: v.upper())

    # Should still validate choice first or pipe correctly
    assert choice_type.convert("a", None, None) == "A"

    with pytest.raises(click.BadParameter):
        choice_type.convert("c", None, None)


def test_param_type_cloning_retains_pipeline():  # R7
    import copy
    import click

    class CustomType(click.ParamType):
        name = "custom"

    pt = CustomType()
    pt.add_validator(lambda v: v * 5)

    pt_copy = copy.copy(pt)
    assert pt_copy.convert(2, None, None) == 10


def test_backwards_compatibility_standard_types():  # R8
    import click

    # Standard types without add_validator should behave completely normally
    assert click.INT.convert("42", None, None) == 42
