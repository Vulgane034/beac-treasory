import { expect, test } from "vitest";
import { axisTicks } from "./axis";

test.each([
  [
    [48.5, 26.2],
    [0, 20, 40, 60],
  ],
  [
    [6.5, -0.8],
    [-5, 0, 5, 10],
  ],
  [
    [4, 0.55],
    [0, 2, 4],
  ],
  [[0, 0], [0]],
])("graduations rondes de %j", (values, ticks) => expect(axisTicks(values, 3)).toEqual(ticks));
