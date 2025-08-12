# path_finding.py
"""Pathfinding algorithms for maze solving"""

import heapq
import random
import time
from collections import deque
from config import GameConfig


class PathFinder:
    def __init__(self):
        """Initialize PathFinder without maze dependency"""
        pass

    def find_path(self, start, end, algorithm, maze, traps=[], teleporters=[]):
        """
        Main pathfinding function that calls the selected algorithm.
        Now considers traps and teleporters.
        """
        height = len(maze)
        width = len(maze[0]) if maze else 0

        # Create efficient lookups for traps and teleporters
        traps_set = {tuple(trap) for trap in traps}
        teleporter_map = {}
        for pos1, pos2 in teleporters:
            teleporter_map[tuple(pos1)] = tuple(pos2)
            teleporter_map[tuple(pos2)] = tuple(pos1)

        start_time = time.time()

        # Pass the lookup structures to the internal algorithm methods
        if algorithm == "BFS":
            result, nodes_explored = self._bfs(
                start, end, maze, width, height, traps_set, teleporter_map
            )
        elif algorithm == "UCS":
            result, nodes_explored = self._ucs(
                start, end, maze, width, height, traps_set, teleporter_map
            )
        elif algorithm == "DFS":
            result, nodes_explored = self._dfs(
                start, end, maze, width, height, traps_set, teleporter_map
            )
        elif algorithm == "DLS":
            result, nodes_explored = self._dls(
                start, end, maze, width, height, traps_set, teleporter_map
            )
        elif algorithm == "IDS":
            result, nodes_explored = self._ids(
                start, end, maze, width, height, traps_set, teleporter_map
            )
        elif algorithm == "Bidirectional":
            result, nodes_explored = self._bidirectional(
                start, end, maze, width, height, traps_set, teleporter_map
            )
        else:
            # Default to BFS
            result, nodes_explored = self._bfs(
                start, end, maze, width, height, traps_set, teleporter_map
            )

        search_time = time.time() - start_time
        return result, nodes_explored, search_time

    def _get_neighbors(self, x, y, teleporter_map):
        """Helper function to get all valid moves from a position, including teleporters."""
        neighbors = []
        # Standard moves
        for dx, dy in GameConfig.DIRECTIONS:
            neighbors.append((x + dx, y + dy))
        # Teleporter move
        if (x, y) in teleporter_map:
            neighbors.append(teleporter_map[(x, y)])
        return neighbors

    def _bfs(self, start, end, maze, width, height, traps_set, teleporter_map):
        """Breadth-First Search - Guarantees shortest path"""
        queue = deque([(start, [start])])
        visited = {tuple(start)}
        nodes_explored = 0

        while queue:
            (x, y), path = queue.popleft()
            nodes_explored += 1

            if [x, y] == end:
                return path, nodes_explored

            for nx, ny in self._get_neighbors(x, y, teleporter_map):
                if (
                    0 <= nx < width
                    and 0 <= ny < height
                    and maze[ny][nx] == 0
                    and (nx, ny) not in visited
                    and (nx, ny) not in traps_set
                ):
                    visited.add((nx, ny))
                    queue.append(([nx, ny], path + [[nx, ny]]))

        return None, nodes_explored

    def _ucs(self, start, end, maze, width, height, traps_set, teleporter_map):
        """Uniform-Cost Search - Like BFS but with priority queue"""
        heap = [(0, start, [start])]  # (cost, position, path)
        visited = set()
        nodes_explored = 0

        while heap:
            cost, (x, y), path = heapq.heappop(heap)
            nodes_explored += 1

            if (x, y) in visited:
                continue
            visited.add((x, y))

            if [x, y] == end:
                return path, nodes_explored

            for nx, ny in self._get_neighbors(x, y, teleporter_map):
                if (
                    0 <= nx < width
                    and 0 <= ny < height
                    and maze[ny][nx] == 0
                    and (nx, ny) not in visited
                    and (nx, ny) not in traps_set
                ):
                    new_cost = cost + 1  # Each step, including teleport, costs 1
                    heapq.heappush(heap, (new_cost, [nx, ny], path + [[nx, ny]]))

        return None, nodes_explored

    def _dfs(self, start, end, maze, width, height, traps_set, teleporter_map):
        """Depth-First Search - May not find shortest path"""
        stack = [(start, [start])]
        visited = set()
        nodes_explored = 0

        while stack:
            (x, y), path = stack.pop()

            if (x, y) in visited:
                continue
            visited.add((x, y))
            nodes_explored += 1

            if [x, y] == end:
                return path, nodes_explored

            # Get neighbors and shuffle for variety
            neighbors = self._get_neighbors(x, y, teleporter_map)
            random.shuffle(neighbors)
            for nx, ny in neighbors:
                if (
                    0 <= nx < width
                    and 0 <= ny < height
                    and maze[ny][nx] == 0
                    and (nx, ny) not in visited
                    and (nx, ny) not in traps_set
                ):
                    stack.append(([nx, ny], path + [[nx, ny]]))

        return None, nodes_explored

    def _dls_recursive(
        self,
        x,
        y,
        end,
        path,
        visited,
        remaining_depth,
        maze,
        width,
        height,
        traps_set,
        teleporter_map,
    ):
        """Recursive helper for Depth-Limited Search"""
        if remaining_depth < 0:
            return None, 0

        if [x, y] == end:
            return path, 1

        visited.add((x, y))
        nodes_explored = 1

        for nx, ny in self._get_neighbors(x, y, teleporter_map):
            if (
                0 <= nx < width
                and 0 <= ny < height
                and maze[ny][nx] == 0
                and (nx, ny) not in visited
                and (nx, ny) not in traps_set
            ):
                result, explored = self._dls_recursive(
                    nx,
                    ny,
                    end,
                    path + [[nx, ny]],
                    visited.copy(),
                    remaining_depth - 1,
                    maze,
                    width,
                    height,
                    traps_set,
                    teleporter_map,
                )
                nodes_explored += explored
                if result:
                    return result, nodes_explored

        return None, nodes_explored

    def _dls(
        self,
        start,
        end,
        maze,
        width,
        height,
        traps_set,
        teleporter_map,
        depth_limit=50,
    ):
        """Depth-Limited Search - DFS with depth limit"""
        return self._dls_recursive(
            start[0],
            start[1],
            end,
            [start],
            set(),
            depth_limit,
            maze,
            width,
            height,
            traps_set,
            teleporter_map,
        )

    def _ids(
        self,
        start,
        end,
        maze,
        width,
        height,
        traps_set,
        teleporter_map,
        max_depth=100,
    ):
        """Iterative Deepening Search - Combines benefits of BFS and DFS"""
        total_nodes_explored = 0

        for depth in range(max_depth):
            result, nodes_explored = self._dls(
                start, end, maze, width, height, traps_set, teleporter_map, depth
            )
            total_nodes_explored += nodes_explored
            if result:
                return result, total_nodes_explored

        return None, total_nodes_explored

    def _bidirectional(
        self, start, end, maze, width, height, traps_set, teleporter_map
    ):
        """Bidirectional Search - Search from both start and end"""
        if start == end:
            return [start], 1

        # Forward search setup
        forward_queue = deque([(start, [start])])
        forward_visited = {tuple(start): [start]}

        # Backward search setup
        backward_queue = deque([(end, [end])])
        backward_visited = {tuple(end): [end]}

        nodes_explored = 0

        while forward_queue and backward_queue:
            # Forward search step
            if len(forward_queue) > 0:
                (x, y), path = forward_queue.popleft()
                nodes_explored += 1

                for nx, ny in self._get_neighbors(x, y, teleporter_map):
                    if (nx, ny) in backward_visited:
                        backward_path = backward_visited[(nx, ny)]
                        return path + backward_path[::-1][1:], nodes_explored

                    if (
                        0 <= nx < width
                        and 0 <= ny < height
                        and maze[ny][nx] == 0
                        and (nx, ny) not in forward_visited
                        and (nx, ny) not in traps_set
                    ):
                        new_path = path + [[nx, ny]]
                        forward_visited[(nx, ny)] = new_path
                        forward_queue.append(([nx, ny], new_path))

            # Backward search step
            if len(backward_queue) > 0:
                (x, y), path = backward_queue.popleft()
                nodes_explored += 1

                for nx, ny in self._get_neighbors(x, y, teleporter_map):
                    if (nx, ny) in forward_visited:
                        forward_path = forward_visited[(nx, ny)]
                        return forward_path + path[::-1][1:], nodes_explored

                    if (
                        0 <= nx < width
                        and 0 <= ny < height
                        and maze[ny][nx] == 0
                        and (nx, ny) not in backward_visited
                        and (nx, ny) not in traps_set
                    ):
                        new_path = path + [[nx, ny]]
                        backward_visited[(nx, ny)] = new_path
                        backward_queue.append(([nx, ny], new_path))

        return None, nodes_explored
