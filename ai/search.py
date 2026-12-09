"""Search algorithms used by the AI.

Tiles are plain tuples (a, b) with a <= b, hands are frozensets of tiles.

  BFS      -> bfs_connectivity : which of my tiles can ever connect to the open ends
  DFS + DP -> dfs_best_chain   : longest chain of my own tiles I can dump (memoised = Dynamic Programming)
  A*       -> astar_go_out     : best plan to empty my hand (f = g + h)
  Minimax  -> minimax_move_values : alpha-beta search over sampled opponent hands
"""
import heapq
import itertools
import time
from collections import deque

LEFT, RIGHT, CENTER = "left", "right", "center"


# ----------------------------------------------------------------- helpers
def tile_pips(tile):
    return tile[0] + tile[1]


def hand_pips(hand):
    return sum(a + b for a, b in hand)


def play_result(tile, side, left, right):
    """Open ends after playing `tile` on `side` (no state is changed)."""
    if left is None:                       # first tile of the game
        return tile[0], tile[1]
    if side == LEFT:
        return (tile[1] if tile[0] == left else tile[0]), right
    return left, (tile[1] if tile[0] == right else tile[0])


def generate_moves(hand, left, right):
    """Legal moves as (tile, side, new_left, new_right).
    When both ends show the same number the two sides are symmetric, so only 'left' is generated."""
    moves = []
    if left is None:
        return [(t, CENTER, t[0], t[1]) for t in hand]
    for t in hand:
        if left in t:
            nl, nr = play_result(t, LEFT, left, right)
            moves.append((t, LEFT, nl, nr))
        if right in t and right != left:
            nl, nr = play_result(t, RIGHT, left, right)
            moves.append((t, RIGHT, nl, nr))
    return moves


# --------------------------------------------------------------------- BFS
def bfs_connectivity(hand, left, right):
    """Breadth-First Search on the 'number graph'.

    Nodes are the numbers 0..6 and every tile of my hand is an edge between its two numbers.
    Starting from the two open ends we expand level by level.
    Returns (reachable_tiles, stranded_tiles, distance_per_number).
    Stranded tiles can not be chained to the board with my own tiles -> I will need luck / draws.
    """
    adjacency = {v: [] for v in range(7)}
    for t in hand:
        adjacency[t[0]].append((t[1], t))
        if t[0] != t[1]:
            adjacency[t[1]].append((t[0], t))
    dist = {}
    queue = deque()
    for start in {left, right}:
        if start is not None:
            dist[start] = 0
            queue.append(start)
    reachable = set()
    while queue:
        v = queue.popleft()
        for w, t in adjacency[v]:
            reachable.add(t)
            if w not in dist:
                dist[w] = dist[v] + 1
                queue.append(w)
    return reachable, set(hand) - reachable, dist


# --------------------------------------------------------------- DFS + DP
def dfs_best_chain(hand, left, right, node_limit=20000):
    """Depth-First Search with memoisation (Dynamic Programming).

    Explores every ordering of my own tiles (ignoring the opponent) and returns
    (tiles_played, pips_dumped, first_move) for the best chain. Bigger = more flexible hand.
    """
    memo = {}
    counter = [0]

    def rec(h, l, r):
        key = (h, l, r)
        if key in memo:
            return memo[key]
        counter[0] += 1
        best = (0, 0, None)
        if counter[0] <= node_limit:
            for tile, side, nl, nr in generate_moves(h, l, r):
                sub = rec(h - {tile}, nl, nr)
                cand = (sub[0] + 1, sub[1] + tile_pips(tile))
                if cand > best[:2]:
                    best = (cand[0], cand[1], (tile, side))
        memo[key] = best
        return best

    return rec(frozenset(hand), left, right)


# ---------------------------------------------------------------------- A*
def astar_go_out(hand, left, right, max_nodes=1500):
    """A* search for a plan that empties my hand.

    g(n) = tiles already played in the plan
    h(n) = tiles still in hand (admissible: every move plays one tile) + small weight * remaining pips,
           the small weight makes the search prefer plans that dump heavy tiles first.
    Returns dict(solved, plan, leftover_pips, expanded). If no full plan exists the best partial plan is returned.
    """
    start = (frozenset(hand), left, right)

    def h(state):
        return len(state[0]) + 0.01 * hand_pips(state[0])

    tie = itertools.count()
    frontier = [(h(start), next(tie), 0, start, ())]
    closed = set()
    best = (hand_pips(start[0]), ())
    expanded = 0
    while frontier and expanded < max_nodes:
        _, _, g, state, path = heapq.heappop(frontier)
        if state in closed:
            continue
        closed.add(state)
        expanded += 1
        cur_hand, l, r = state
        leftover = hand_pips(cur_hand)
        if leftover < best[0] or (leftover == best[0] and len(path) > len(best[1])):
            best = (leftover, path)
        if not cur_hand:
            return {"solved": True, "plan": list(path), "leftover": 0, "expanded": expanded}
        for tile, side, nl, nr in generate_moves(cur_hand, l, r):
            nxt = (cur_hand - {tile}, nl, nr)
            if nxt not in closed:
                heapq.heappush(frontier, (g + 1 + h(nxt), next(tie), g + 1, nxt, path + ((tile, side),)))
    return {"solved": False, "plan": list(best[1]), "leftover": best[0], "expanded": expanded}


# ----------------------------------------------------------------- Minimax
class SearchTimeout(Exception):
    pass


def terminal_value(state):
    """Score from the AI's point of view (turn 0 = AI). None if the game is not over."""
    my, opp, bone, l, r, turn, passes = state
    if not my:
        return 1000 + hand_pips(opp)
    if not opp:
        return -1000 - hand_pips(my)
    if passes >= 2:                                   # blocked: lowest pip total wins
        d = hand_pips(opp) - hand_pips(my)
        return 500 + d if d > 0 else (-500 + d if d < 0 else 0)
    return None


def evaluate_leaf(state):
    """Static evaluation of a non-terminal position (higher = better for the AI)."""
    my, opp, bone, l, r, turn, passes = state
    score = (hand_pips(opp) - hand_pips(my)) + 2 * (len(opp) - len(my))
    my_mob = sum(1 for t in my if l in t or r in t)
    opp_mob = sum(1 for t in opp if l in t or r in t)
    return score + 1.5 * (my_mob - opp_mob)


def expand(state):
    """Successors of a state. Drawing is resolved here: a player without a move draws from the
    (sampled) boneyard until a move exists; if the boneyard is empty the player passes."""
    my, opp, bone, l, r, turn, passes = state
    hand = my if turn == 0 else opp
    moves = generate_moves(hand, l, r)
    while not moves and bone:
        hand = hand | {bone[0]}
        bone = bone[1:]
        moves = generate_moves(hand, l, r)
    if turn == 0:
        my = hand
    else:
        opp = hand
    if not moves:
        return [(None, (my, opp, bone, l, r, 1 - turn, passes + 1))]
    moves.sort(key=lambda m: -tile_pips(m[0]))      # simple move ordering helps alpha-beta
    out = []
    for tile, side, nl, nr in moves:
        if turn == 0:
            out.append(((tile, side), (hand - {tile}, opp, bone, nl, nr, 1, 0)))
        else:
            out.append(((tile, side), (my, hand - {tile}, bone, nl, nr, 0, 0)))
    return out


def alphabeta(state, depth, alpha, beta, ctx):
    ctx["nodes"] += 1
    if ctx["nodes"] & 255 == 0 and time.time() > ctx["deadline"]:
        raise SearchTimeout
    tv = terminal_value(state)
    if tv is not None:
        return tv
    if depth == 0:
        return evaluate_leaf(state)
    if state[5] == 0:                                  # AI maximises
        value = float("-inf")
        for _, nxt in expand(state):
            value = max(value, alphabeta(nxt, depth - 1, alpha, beta, ctx))
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value
    value = float("inf")                               # opponent minimises
    for _, nxt in expand(state):
        value = min(value, alphabeta(nxt, depth - 1, alpha, beta, ctx))
        beta = min(beta, value)
        if alpha >= beta:
            break
    return value


def sample_world(unseen, opp_size, voids, rng):
    """Determinisation: guess one possible opponent hand + boneyard order.
    Tiles containing a number the opponent is known to lack are kept out of his hand."""
    possible = [t for t in unseen if t[0] not in voids and t[1] not in voids]
    impossible = [t for t in unseen if t not in possible]
    if len(possible) >= opp_size:
        opp = rng.sample(possible, opp_size)
    else:                                              # inconsistent info -> be tolerant
        opp = possible + rng.sample(impossible, opp_size - len(possible))
    rest = [t for t in unseen if t not in opp]
    rng.shuffle(rest)
    return frozenset(opp), tuple(rest)


def minimax_move_values(my_hand, unseen, opp_size, voids, left, right, root_moves,
                        max_depth, samples, time_limit, rng):
    """Average minimax value of every root move over several sampled opponent hands
    (Perfect-Information Monte-Carlo) with iterative deepening and a time limit.
    root_moves: list of (tile_tuple, side). Returns (values dict, stats dict)."""
    worlds = [sample_world(unseen, opp_size, voids, rng) for _ in range(samples)]
    ctx = {"nodes": 0, "deadline": time.time() + time_limit}
    hand = frozenset(my_hand)
    values = {m: 0.0 for m in root_moves}
    depth_done = 0
    for depth in range(1, max_depth + 1):
        try:
            totals = {m: 0.0 for m in root_moves}
            for opp, bone in worlds:
                for tile, side in root_moves:
                    nl, nr = play_result(tile, side, left, right)
                    state = (hand - {tile}, opp, bone, nl, nr, 1, 0)
                    totals[(tile, side)] += alphabeta(state, depth - 1, float("-inf"), float("inf"), ctx)
        except SearchTimeout:
            break
        values = {m: totals[m] / len(worlds) for m in root_moves}
        depth_done = depth
    return values, {"depth": depth_done, "worlds": len(worlds), "nodes": ctx["nodes"]}
