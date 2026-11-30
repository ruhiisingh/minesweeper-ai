from math import comb, log2
import random

import reader
EDGE = -1
'''
Scaffolding for solver AI later.
Holds functions that will be used for patterns
'''

def get_neighbors(board, row, col):
    rows, columns = board.shape

    # Formatted to make it easier for later stuff
    offsets = [
        (-1, -1), (-1, 0), (-1, 1),
        ( 0, -1),          ( 0, 1),
        ( 1, -1), ( 1, 0), ( 1, 1),
    ]

    neighbors = []

    for row_offset, col_offset in offsets:
        neighbor_row = row + row_offset
        neighbor_col = col + col_offset
        """
        Edge case, target tile e.g. bottom left corner, it's neighbors to it's left and bottom just do not exist.
        This basically covers those issues and just wont append them to the list that gets returned.
        Game makes use of this and i just moved it over here as well
        """
        if 0 <= neighbor_row < rows and 0 <= neighbor_col < columns:
            neighbors.append((neighbor_row, neighbor_col))

    return neighbors


def find_mines(board):
    """Return coordinates to flag, assuming existing flags are correct."""
    rows, columns = board.shape
    tiles_to_flag = set()

    for row in range(rows):
        for col in range(columns):
            number = board[row, col]

            # Only revealed numbers provide a mine count for this rule.
            if not 1 <= number <= 8:
                continue

            flagged_count = 0
            unknown_neighbors = []

            for neighbor_row, neighbor_col in get_neighbors(board, row, col):
                neighbor = board[neighbor_row, neighbor_col]

                if neighbor == reader.FLAG:
                    flagged_count += 1
                elif neighbor == reader.UNKNOWN:
                    unknown_neighbors.append((neighbor_row, neighbor_col))

            remaining_mines = number - flagged_count

            if unknown_neighbors and remaining_mines == len(unknown_neighbors):
                tiles_to_flag.update(unknown_neighbors)

    return tiles_to_flag


def find_safe_tiles(board):
    """Return coordinates safe to reveal beside revealed empty tiles."""
    rows, columns = board.shape
    safe_tiles = set()

    for row in range(rows):
        for col in range(columns):
            num = board[row, col]

            # EMPTY is a revealed zero; UNKNOWN (0) is still covered.
            if board[row, col] == reader.EMPTY:
                num = 0
            elif not 1 <= num <= 8:
                continue

            # Initialization, to get tiles revealed
            flagged_neighbors = 0
            unknown_neighbors = []

            """
            For a target tile, retrieve all neighbors
            define how many neighboring tiles are flagged.
            Check if num of flagged tiles matches target,
            if so update & in main function reveal neighbors
            deemed safe.
            """
            for neighbor_row, neighbor_col in get_neighbors(board, row, col):
                neighbor = board[neighbor_row, neighbor_col]

                if neighbor == reader.FLAG:
                    flagged_neighbors += 1
                elif neighbor == reader.UNKNOWN:
                    unknown_neighbors.append((neighbor_row, neighbor_col))
            if flagged_neighbors == num:
                safe_tiles.update(unknown_neighbors)

    return safe_tiles


def find_safe_tiles_from_total(board, total_mines):
    """If all mines have been correctly flagged, every remaining covered tile is safe"""
    rows, columns = board.shape
    unknown_tiles = []
    total_flagged = 0
    safe_tiles = set()

    for row in range(rows):
        for col in range(columns):
            # if the tile is covered and has not been flagged yet
            if board[row, col] == reader.UNKNOWN:
                unknown_tiles.append((row,col))
            # if the tile has been flagged
            elif board[row, col] == reader.FLAG:
                total_flagged += 1

    # if the number of flagged tiles is equal to number of mines, then there are no more mines
    if total_flagged == total_mines:
        safe_tiles.update(unknown_tiles)

    return safe_tiles


def find_mines_from_total(board, total_mines):
    """Flags remaining tiles if the number of mines left is the number of unflagged covered tiles"""
    rows, columns = board.shape
    unknown_tiles = []
    total_flagged = 0
    mine_tiles = set()

    for row in range(rows):
        for col in range(columns):
            # if the tile is covered and has not been flagged yet
            if board[row, col] == reader.UNKNOWN:
                unknown_tiles.append((row, col))
            # if the tile has been flagged
            elif board[row, col] == reader.FLAG:
                total_flagged += 1

    # calculates the number of mines to locate
    mines_remaining = total_mines - total_flagged

    # if the number of mines left to find is the same as the number of covered tiles, every covered tile should be a mine
    if mines_remaining == len(unknown_tiles):
        mine_tiles.update(unknown_tiles)

    return mine_tiles


def find_subset_moves(board):
    """Return (safe_tiles, mine_tiles), reusing derived subset groups.

    Existing flags are assumed correct. The input board is left unchanged.
    """
    constraints = _get_clue_constraints(board)
    if constraints is None:
        return set(), set()
    return _find_group_moves(constraints, allow_overlap=False) or (set(), set())


def find_overlap_moves(board):
    """Return certain moves from chained subset and partial-overlap deductions."""
    constraints = _get_clue_constraints(board)
    if constraints is None:
        return set(), set()
    return _find_group_moves(constraints, allow_overlap=True) or (set(), set())


def find_arrangement_moves(board, max_unknowns=15):
    """Return certain moves across all valid layouts in small connected groups.

    Groups with more than max_unknowns covered tiles are skipped. Existing
    flags are assumed correct, and the input board is left unchanged.
    """
    constraints = _get_clue_constraints(board)
    if constraints is None:
        return set(), set()
    return _find_arrangement_moves(constraints, max_unknowns) or (set(), set())


def find_advanced_moves(board, max_unknowns=15):
    """Combine chained group deductions and small-group arrangement searches."""
    constraints = _get_clue_constraints(board)
    if constraints is None:
        return set(), set()

    group_moves = _find_group_moves(constraints, allow_overlap=True)
    arrangement_moves = _find_arrangement_moves(constraints, max_unknowns)
    if group_moves is None or arrangement_moves is None:
        return set(), set()

    safe_tiles, mine_tiles = group_moves
    safe_tiles.update(arrangement_moves[0])
    mine_tiles.update(arrangement_moves[1])
    return safe_tiles, mine_tiles


"""
Pairwise based method of solving the board, which calculates a partial frontier state.
It'll be more of the statistical/arithmetic method, where there is a forced move which might
help progress fowards, but when there is no defined move from this check. Along with the earlier checks
in ai.py, means we have to rely on decision trees from here, or find some other method of progression.
"""
def find_pattern_moves(board):
    """
    Return (safe_tiles, tiles_to_flag) using pairwise clue constraints.

    Existing flags are assumed to be correct.
    Preliminary pretty much half asses attempt for CSP related solving.
    More of an pattern checker than anything.
    """
    rows, columns = board.shape
    constraints = {}

    for row in range(rows):
        # Vist each tile
        for col in range(columns):
            number = board[row, col]

            if number == reader.EMPTY:
                number = 0
            elif not 1 <= number <= 8:
                continue

            unknown = set()
            flagged = 0
            # Check target/clue tile's neighbors
            # Count flagged versus unknown tiles in neighbors
            for neighbor_row, neighbor_col in get_neighbors(board, row, col):
                value = board[neighbor_row, neighbor_col]

                if value == reader.FLAG:
                    flagged += 1
                elif value == reader.UNKNOWN:
                    unknown.add((neighbor_row, neighbor_col))
            """
            Remaning produces the constraint, e.g. tile reveals clue 3.
            With a adjacent flag the constraint A + B + C = 2 is made.
            """
            remaining = int(number) - flagged

            if not 0 <= remaining <= len(unknown):
                raise ValueError(
                    f"Clue at {(row, col)} conflicts with neighboring flags."
                )

            if not unknown:
                continue

            cells = frozenset(unknown)

            if cells in constraints and constraints[cells] != remaining:
                raise ValueError("The same cells have conflicting mine counts.")
            # Stores the relationship, basically keeps all the mine-count equations
            # Across many different simulations
            constraints[cells] = remaining

    safe_tiles = set()
    tiles_to_flag = set()

    # Checks the constraints independently, where 0 is equivalent to no mines remaining
    # 1 is where each cell must contain a mine
    for cells, remaining in constraints.items():
        if remaining == 0:
            safe_tiles.update(cells)
        elif remaining == len(cells):
            tiles_to_flag.update(cells)

    # Loops through comparisons of constraints, no-double counting
    # e.g. Constaint 1 vs Constraint 0
    # Then Constraint 0 vs Constraint 1 is ignored later
    items = list(constraints.items())
    # enumerate(items) is the position + constraint
    for index, (left, left_count) in enumerate(items):
        # items[index + 1] is the following constraint
        for right, right_count in items[index + 1:]:
            shared = left & right

            if not shared:
                continue

            left_only = left - right
            right_only = right - left

            # Both clues constrain how many mines can occupy their overlap.
            # E.g. in the 1 2 1 pattern, if theres a mine in the center
            # where 2 is located, it satisfies both clue 1, but clue 2 is not satisfied
            # so there is no shared mines between clue's 1.
            shared_min = max(
                0,
                left_count - len(left_only),
                right_count - len(right_only),
            )
            shared_max = min(
                len(shared),
                left_count,
                right_count,
            )

            if shared_min > shared_max:
                raise ValueError("Overlapping clues have conflicting counts.")

            groups = (
                (shared, shared_min, shared_max),
                (
                    left_only,
                    left_count - shared_max,
                    left_count - shared_min,
                ),
                (
                    right_only,
                    right_count - shared_max,
                    right_count - shared_min,
                ),
            )

            # Finds forced moves in the groups defined above
            # Exlcusive & shared groups are tested here
            for cells, minimum, maximum in groups:
                if not cells:
                    continue

                if maximum == 0: # group must not have a mine
                    safe_tiles.update(cells)
                elif minimum == len(cells): # all cells must contain a mine
                    tiles_to_flag.update(cells)

    if safe_tiles & tiles_to_flag:
        raise ValueError("Conflicting deductions: a tile is both safe and mined.")

    return safe_tiles, tiles_to_flag


def get_tree_attributes(board, row, col):
    rows, columns = board.shape

    # Formatted to make it easier for later stuff
    offsets = [
            (-1, -1), (-1, 0), (-1, 1),
            ( 0, -1),          ( 0, 1),
            ( 1, -1), ( 1, 0), ( 1, 1),
        ]

    attributes = []

    for row_offset, col_offset in offsets:
        neighbor_row = row + row_offset
        neighbor_col = col + col_offset
        """
        Edge case, target tile e.g. bottom left corner, it's neighbors to it's left and bottom just do not exist.
        This basically covers those issues and just wont append them to the list that gets returned.
        Game makes use of this and i just moved it over here as well
        """
        if 0 <= neighbor_row < rows and 0 <= neighbor_col < columns:
            attributes.append(int(board[neighbor_row, neighbor_col]))
        #Makes any edge read in -1
        else:
            attributes.append(EDGE)
    return attributes


def _get_clue_constraints(board):
    """Map each unknown-neighbor group to its remaining mine count.

    Return None if a clue contradicts the visible board or existing flags.
    """
    rows, columns = board.shape
    constraints = {}

    # Each clue gives an unknown-neighbor group and its remaining mine count.
    for row in range(rows):
        for col in range(columns):
            number = board[row, col]

            if number == reader.EMPTY:
                number = 0
            elif not 1 <= number <= 8:
                continue

            flagged_count = 0
            unknown_neighbors = set()

            for neighbor_row, neighbor_col in get_neighbors(board, row, col):
                neighbor = board[neighbor_row, neighbor_col]

                if neighbor == reader.FLAG:
                    flagged_count += 1
                elif neighbor == reader.UNKNOWN:
                    unknown_neighbors.add((neighbor_row, neighbor_col))

            remaining_mines = int(number) - flagged_count

            if not 0 <= remaining_mines <= len(unknown_neighbors):
                return None
            if not unknown_neighbors:
                continue

            group = frozenset(unknown_neighbors)
            if group in constraints and constraints[group] != remaining_mines:
                return None
            constraints[group] = remaining_mines

    return constraints


def _find_group_moves(constraints, allow_overlap, max_groups=512):
    """Keep derived groups for further comparisons, with a bounded group count."""
    groups = dict(constraints)
    pending = list(groups)
    group_limit = max(max_groups, len(groups))

    safe_tiles = set()
    mine_tiles = set()

    def add_group(tiles, mines):
        if not 0 <= mines <= len(tiles):
            return False
        if not tiles:
            return True
        if tiles in groups and groups[tiles] != mines:
            return False

        if mines == 0:
            safe_tiles.update(tiles)
        elif mines == len(tiles):
            mine_tiles.update(tiles)

        if tiles not in groups and len(groups) < group_limit:
            groups[tiles] = mines
            pending.append(tiles)
        return True

    while pending:
        group = pending.pop()
        count = groups[group]
        if not add_group(group, count):
            return None

        for other, other_count in list(groups.items()):
            if group < other:
                derived = [(other - group, other_count - count)]
            elif other < group:
                derived = [(group - other, count - other_count)]
            elif allow_overlap and group != other and group & other:
                shared = group & other
                group_only = group - other
                other_only = other - group

                # Both clues restrict how many mines their shared tiles can hold.
                minimum_shared = max(0, count - len(group_only),
                                     other_count - len(other_only))
                maximum_shared = min(len(shared), count, other_count)
                if minimum_shared > maximum_shared:
                    return None
                if minimum_shared != maximum_shared:
                    continue

                derived = [
                    (shared, minimum_shared),
                    (group_only, count - minimum_shared),
                    (other_only, other_count - minimum_shared),
                ]
            else:
                continue

            for tiles, mines in derived:
                if not add_group(tiles, mines):
                    return None

    if safe_tiles & mine_tiles:
        return None
    return safe_tiles, mine_tiles


def _constraint_components(constraints):
    """Split clues into independent groups connected by shared unknown tiles."""
    groups_by_tile = {}
    for group in constraints:
        for tile in group:
            groups_by_tile.setdefault(tile, []).append(group)

    remaining = set(constraints)
    while remaining:
        first = remaining.pop()
        component = {first: constraints[first]}
        tiles = set(first)
        pending = list(first)

        while pending:
            tile = pending.pop()
            for group in groups_by_tile[tile]:
                if group not in remaining:
                    continue
                remaining.remove(group)
                component[group] = constraints[group]
                new_tiles = group - tiles
                tiles.update(new_tiles)
                pending.extend(new_tiles)

        yield component, tiles


def _search_arrangements(constraints, tiles):
    """Intersect all valid layouts to find always-mined and always-safe tiles."""
    clues = list(constraints.items())
    groups_by_tile = {tile: [] for tile in tiles}
    for index, (group, _) in enumerate(clues):
        for tile in group:
            groups_by_tile[tile].append(index)

    # Start with tiles constrained by the most clues, to reject bad layouts sooner.
    ordered_tiles = sorted(tiles, key=lambda tile: (-len(groups_by_tile[tile]), tile))
    assigned_mines = [0] * len(clues)
    unassigned_tiles = [len(group) for group, _ in clues]
    placement = set()
    always_mines = set(tiles)
    possible_mines = set()
    solutions = 0

    def search(position):
        nonlocal solutions
        if position == len(ordered_tiles):
            solutions += 1
            always_mines.intersection_update(placement)
            possible_mines.update(placement)
            return

        tile = ordered_tiles[position]
        affected = groups_by_tile[tile]

        for is_mine in (0, 1):
            for index in affected:
                assigned_mines[index] += is_mine
                unassigned_tiles[index] -= 1

            # A partial layout is possible only if each clue can still be met.
            valid = all(
                assigned_mines[index] <= clues[index][1]
                <= assigned_mines[index] + unassigned_tiles[index]
                for index in affected
            )
            if valid:
                if is_mine:
                    placement.add(tile)
                search(position + 1)
                if is_mine:
                    placement.remove(tile)

            for index in affected:
                assigned_mines[index] -= is_mine
                unassigned_tiles[index] += 1

    search(0)
    if solutions == 0:
        return None
    return set(tiles) - possible_mines, always_mines


def _find_arrangement_moves(constraints, max_unknowns):
    if max_unknowns < 0:
        raise ValueError("max_unknowns must be zero or greater")

    safe_tiles = set()
    mine_tiles = set()
    for component, tiles in _constraint_components(constraints):
        if len(tiles) > max_unknowns:
            continue
        moves = _search_arrangements(component, tiles)
        if moves is None:
            return None
        safe_tiles.update(moves[0])
        mine_tiles.update(moves[1])

    return safe_tiles, mine_tiles

def _count_arrangements(constraints, tiles):
    """Count layouts and tile-mine occurrences, grouped by component mine count.

    Return (layouts_by_mines, {tile: {mine_count: occurrences}}), or None
    when no layout satisfies the component's clues.
    """
    clues = list(constraints.items())
    groups_by_tile = {tile: [] for tile in tiles}
    for index, (group, _) in enumerate(clues):
        for tile in group:
            groups_by_tile[tile].append(index)

    ordered_tiles = sorted(tiles, key=lambda tile: (-len(groups_by_tile[tile]), tile))
    assigned_mines = [0] * len(clues)
    unassigned_tiles = [len(group) for group, _ in clues]
    placement = set()
    mine_counts = {tile: {} for tile in tiles}
    layouts_by_mines = {}

    def search(position):
        if position == len(ordered_tiles):
            mines = len(placement)
            layouts_by_mines[mines] = layouts_by_mines.get(mines, 0) + 1
            for tile in placement:
                counts = mine_counts[tile]
                counts[mines] = counts.get(mines, 0) + 1
            return

        tile = ordered_tiles[position]
        affected = groups_by_tile[tile]

        for is_mine in (0, 1):
            for index in affected:
                assigned_mines[index] += is_mine
                unassigned_tiles[index] -= 1

            valid = all(
                assigned_mines[index] <= clues[index][1]
                <= assigned_mines[index] + unassigned_tiles[index]
                for index in affected
            )
            if valid:
                if is_mine:
                    placement.add(tile)
                search(position + 1)
                if is_mine:
                    placement.remove(tile)

            for index in affected:
                assigned_mines[index] -= is_mine
                unassigned_tiles[index] += 1

    search(0)
    if not layouts_by_mines:
        return None
    return layouts_by_mines, mine_counts


class MineProbabilities(dict):
    """Tile risks with explicit exact/sampled/unresolved component metadata."""

    def __init__(
        self, values=(), *, exact=True, sampled_components=0, unresolved_components=0
    ):
        super().__init__(values)
        self.exact = exact
        self.sampled_components = sampled_components
        self.unresolved_components = unresolved_components


def _sample_arrangements(constraints, tiles, attempts, node_budget, rng):
    """Estimate component counts using bounded sequential importance sampling.

    Feasible branch choices have equal proposal probability; inverse-proposal
    weights correct the bias toward layouts reached through fewer choices.
    Failed and unfinished attempts contribute no counts, not proof of failure.
    The iterative search visits at most node_budget variables across attempts.
    """
    if attempts == 0 or node_budget == 0:
        return None

    clues = list(constraints.items())
    groups_by_tile = {tile: [] for tile in tiles}
    for index, (group, _) in enumerate(clues):
        for tile in group:
            groups_by_tile[tile].append(index)
    ordered_tiles = sorted(tiles, key=lambda tile: (-len(groups_by_tile[tile]), tile))
    layouts_by_mines = {}
    mine_counts = {tile: {} for tile in tiles}
    nodes = 0

    for _ in range(attempts):
        if nodes >= node_budget:
            break
        assigned_mines = [0] * len(clues)
        unassigned_tiles = [len(group) for group, _ in clues]
        placement = set()
        weight = 1

        for tile in ordered_tiles:
            if nodes >= node_budget:
                break
            nodes += 1
            affected = groups_by_tile[tile]
            choices = [
                is_mine for is_mine in (0, 1)
                if all(
                    assigned_mines[index] + is_mine <= clues[index][1]
                    <= assigned_mines[index] + is_mine + unassigned_tiles[index] - 1
                    for index in affected
                )
            ]
            if not choices:
                break
            weight *= len(choices)
            is_mine = rng.choice(choices) if len(choices) > 1 else choices[0]
            if is_mine:
                placement.add(tile)
            for index in affected:
                assigned_mines[index] += is_mine
                unassigned_tiles[index] -= 1
        else:
            mines = len(placement)
            layouts_by_mines[mines] = layouts_by_mines.get(mines, 0) + weight
            for tile in placement:
                counts = mine_counts[tile]
                counts[mines] = counts.get(mines, 0) + weight

    if not layouts_by_mines:
        return None
    return layouts_by_mines, mine_counts


def _combine_mine_counts(left, right, max_mines):
    """Convolve independent layout counts, discarding excessive mine totals."""
    combined = {}
    for left_mines, left_count in left.items():
        for right_mines, right_count in right.items():
            mines = left_mines + right_mines
            if mines <= max_mines:
                combined[mines] = (
                    combined.get(mines, 0) + left_count * right_count
                )
    return combined


def _weighted_probabilities(components, unknown_tiles, remaining_mines):
    """Condition exact or importance-weighted component counts on the total."""
    frontier = {tile for _, counts in components for tile in counts}
    others = [tile for tile in unknown_tiles if tile not in frontier]
    # Keep integer counts throughout; whole-board layout counts can exceed
    # floating-point range even on moderately sized boards.
    prefix = [{0: 1}]
    for layouts, _ in components:
        prefix.append(_combine_mine_counts(prefix[-1], layouts, remaining_mines))

    minimum_background = max(
        0, remaining_mines - sum(max(layouts) for layouts, _ in components)
    )
    maximum_background = min(
        len(others),
        remaining_mines - sum(min(layouts) for layouts, _ in components),
    )
    background = {
        mines: comb(len(others), mines)
        for mines in range(minimum_background, maximum_background + 1)
    }
    suffix = [None] * (len(components) + 1)
    suffix[-1] = background
    for index in range(len(components) - 1, -1, -1):
        suffix[index] = _combine_mine_counts(
            components[index][0], suffix[index + 1], remaining_mines
        )

    total_layouts = suffix[0].get(remaining_mines, 0)
    if total_layouts == 0:
        return {}

    probabilities = {}
    for index, (layouts, tile_counts) in enumerate(components):
        # Prefix/suffix products give each local layout's number of compatible
        # completions without enumerating the Cartesian product of layouts.
        outside = _combine_mine_counts(
            prefix[index], suffix[index + 1], remaining_mines
        )
        weights = {
            mines: outside.get(remaining_mines - mines, 0) for mines in layouts
        }
        for tile, counts in tile_counts.items():
            mined_layouts = sum(
                count * weights[mines] for mines, count in counts.items()
            )
            probabilities[tile] = mined_layouts / total_layouts

    if others:
        background_mines = sum(
            count
            * background.get(remaining_mines - mines, 0)
            * (remaining_mines - mines)
            for mines, count in prefix[-1].items()
        )
        density = background_mines / (len(others) * total_layouts)
        for tile in others:
            probabilities[tile] = density

    return probabilities


def estimate_mine_probabilities(
    board, total_mines, max_unknowns=20, *,
    sample_attempts=128, sample_node_budget=20_000, seed=0,
):
    """Return MineProbabilities, conditioning tile risks on the global mine total.

    Small components are enumerated exactly. Larger components use seeded
    importance sampling, bounded per component by sample_attempts and visited
    variables (sample_node_budget). Either limit can be zero to disable sampling.

    Approximate estimates blend 90% sample-informed probabilities with 10% of
    the relaxed model that pools oversized components as unconstrained tiles.
    This retains mine-total conservation without treating unobserved events as
    certain. If samples have no globally compatible support, use the relaxed
    model instead: sampling failure does not prove a contradiction.

    The returned dict's exact, sampled_components, and unresolved_components
    attributes distinguish exhaustive inference from approximation. Flags are
    assumed correct. Neither the board nor global random state is modified.
    """
    for name, limit in (
        ("max_unknowns", max_unknowns),
        ("sample_attempts", sample_attempts),
        ("sample_node_budget", sample_node_budget),
    ):
        if limit < 0:
            raise ValueError(f"{name} must be zero or greater")

    constraints = _get_clue_constraints(board)
    if constraints is None:
        return MineProbabilities()

    rows, columns = board.shape
    unknown_tiles = []
    flagged = 0
    for row in range(rows):
        for col in range(columns):
            if board[row, col] == reader.UNKNOWN:
                unknown_tiles.append((row, col))
            elif board[row, col] == reader.FLAG:
                flagged += 1
    remaining_mines = int(total_mines) - flagged
    if not 0 <= remaining_mines <= len(unknown_tiles):
        return MineProbabilities()

    exact_components = []
    oversized = []
    for component, tiles in sorted(
        _constraint_components(constraints), key=lambda item: min(item[1])
    ):
        if len(tiles) > max_unknowns:
            oversized.append((component, tiles))
            continue
        counts = _count_arrangements(component, tiles)
        if counts is None:
            return MineProbabilities()
        exact_components.append(counts)

    relaxed = _weighted_probabilities(exact_components, unknown_tiles, remaining_mines)
    if not oversized or not relaxed:
        return MineProbabilities(relaxed)

    rng = random.Random(seed)
    sampled = []
    for component, tiles in oversized:
        counts = _sample_arrangements(
            component, tiles, sample_attempts, sample_node_budget, rng
        )
        if counts is not None:
            sampled.append(counts)

    if sampled:
        informed = _weighted_probabilities(
            exact_components + sampled, unknown_tiles, remaining_mines
        )
        if informed:
            blended = {
                tile: 0.9 * informed[tile] + 0.1 * relaxed[tile]
                for tile in unknown_tiles
            }
            return MineProbabilities(
                blended, exact=False, sampled_components=len(sampled),
                unresolved_components=len(oversized) - len(sampled),
            )

    return MineProbabilities(
        relaxed, exact=False, unresolved_components=len(oversized)
    )


def _reveal_information(board, tile, probabilities):
    """Estimate clue entropy in bits using independent neighbor marginals.

    This bounded heuristic ignores correlations and survival conditioning;
    it is not an exact joint-model information gain. Known flags only shift
    the clue value, so they do not change its entropy.
    """
    distribution = [1.0]
    for neighbor in get_neighbors(board, *tile):
        if board[neighbor] != reader.UNKNOWN:
            continue
        risk = probabilities[neighbor]
        updated = [0.0] * (len(distribution) + 1)
        for mines, probability in enumerate(distribution):
            updated[mines] += probability * (1.0 - risk)
            updated[mines + 1] += probability * risk
        distribution = updated
    return -sum(value * log2(value) for value in distribution if value > 0.0)


def find_best_guess(
    board, total_mines, max_unknowns=20, *,
    sample_attempts=128, sample_node_budget=20_000, seed=0,
):
    """Minimize mine risk, then prefer informative reveals, then coordinates."""
    probabilities = estimate_mine_probabilities(
        board, total_mines, max_unknowns,
        sample_attempts=sample_attempts, sample_node_budget=sample_node_budget, seed=seed,
    )
    if not probabilities:
        return None
    minimum_risk = min(probabilities.values())
    # Only numerical ties may trade places; a proven-safe tile never loses to
    # a positive-risk tile, even when the latter would reveal more information.
    tolerance = 0.0 if minimum_risk == 0.0 else 1e-12
    candidates = [
        tile for tile, risk in probabilities.items()
        if risk <= minimum_risk + tolerance
    ]
    return min(
        candidates,
        key=lambda tile: (-_reveal_information(board, tile, probabilities), tile),
    )