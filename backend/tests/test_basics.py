def calculate_error_rate(errors, requests):
    if requests == 0:
        return 0

    return (errors / requests) * 100


def test_error_rate():
    result = calculate_error_rate(10, 100)

    assert result == 10


def test_zero_requests():
    result = calculate_error_rate(0, 0)

    assert result == 0