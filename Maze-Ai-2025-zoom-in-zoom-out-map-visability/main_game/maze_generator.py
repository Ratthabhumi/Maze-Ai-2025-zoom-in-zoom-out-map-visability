# maze_generator.py
"""Maze generation and setup functionality"""

import random
from config import GameConfig
from path_finding import PathFinder  # Import the PathFinder to verify solvability


class MazeGenerator:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        # Instantiate a pathfinder for internal use
        self.path_finder = PathFinder()

    def _generate_base_maze(self):
        """Internal method to generate one instance of a maze, which may or may not be solvable."""
        maze = [[1 for _ in range(self.width)] for _ in range(self.height)]

        # Create main path using recursive backtracking
        stack = []
        start_x, start_y = 1, 1
        maze[start_y][start_x] = 0
        stack.append((start_x, start_y))

        directions = [(0, 2), (2, 0), (0, -2), (-2, 0)]

        while stack:
            current_x, current_y = stack[-1]
            neighbors = []

            for dx, dy in directions:
                nx, ny = current_x + dx, current_y + dy
                if (
                    0 < nx < self.width - 1
                    and 0 < ny < self.height - 1
                    and maze[ny][nx] == 1
                ):
                    neighbors.append((nx, ny, dx // 2, dy // 2))

            if neighbors:
                nx, ny, wall_x, wall_y = random.choice(neighbors)
                maze[current_y + wall_y][current_x + wall_x] = 0
                maze[ny][nx] = 0
                stack.append((nx, ny))
            else:
                stack.pop()

        # Add extra connections to create loops
        for _ in range(self.width):
            x = random.randrange(1, self.width - 1, 2)
            y = random.randrange(1, self.height - 1, 2)
            if maze[y][x] == 0:
                for dx, dy in GameConfig.DIRECTIONS:
                    nx, ny = x + dx, y + dy
                    if (
                        0 < nx < self.width - 1
                        and 0 < ny < self.height - 1
                        and maze[ny][nx] == 1
                        and random.random() < 0.6
                    ):
                        maze[ny][nx] = 0
                        break

        # Ensure start and end points are open paths
        maze[1][1] = 0
        maze[self.height - 2][self.width - 2] = 0

        return maze

    def generate_maze(self):
        """
        Generate a maze and verify it is solvable before returning.
        This is the new public method that guarantees a valid maze.
        """
        while True:
            maze = self._generate_base_maze()

            # Use the pathfinder to check for a solution from start to end.
            # No need to check for traps/teleporters here as they don't exist yet.
            path, _, _ = self.path_finder.find_path(
                start=[1, 1],
                end=[self.width - 2, self.height - 2],
                algorithm="BFS",
                maze=maze,
            )

            # If a path is found, the maze is solvable and we can return it.
            if path:
                return maze

            # If no path is found, the loop continues and generates a new maze.

    def get_empty_spaces(self, maze, exclude_positions=None):
        """Get all empty spaces in the maze, excluding specified positions"""
        if exclude_positions is None:
            exclude_positions = [[1, 1], [self.width - 2, self.height - 2]]

        empty_spaces = []
        for y in range(1, self.height - 1):
            for x in range(1, self.width - 1):
                if maze[y][x] == 0 and [x, y] not in exclude_positions:
                    empty_spaces.append([x, y])
        return empty_spaces
