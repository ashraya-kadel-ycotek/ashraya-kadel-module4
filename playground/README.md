# utils.py

Small helper functions.

## Functions

### `calculate_average(numbers)`

Return the arithmetic mean of a collection of numbers.

- **Parameters:** `numbers` (`Iterable[float] | None`): the values to average.
- **Returns:** `float`: the mean, or `0.0` if `numbers` is `None` or empty.
- Any iterable is accepted (including generators); it is consumed once.

```python
calculate_average([1, 2, 3, 4])  # 2.5
calculate_average([])            # 0.0
calculate_average(None)          # 0.0
```

### `get_user_name(user)`

Return a user's name in upper case.

- **Parameters:** `user` (`Any`): expected to be a `dict` with a `"name"` key.
- **Returns:** `str`: the upper-cased name, or `""` if `user` is not a dict, has no `"name"` key, or the name is not a string.

```python
get_user_name({"name": "alice"})  # "ALICE"
get_user_name({"name": None})     # ""
get_user_name({})                 # ""
get_user_name("alice")            # ""
```
