// The page in docs/ must say the same as the real tests, for every door that they tried.
const test = require("node:test");
const assert = require("node:assert");
const { ATTACKERS, GOALS, MAY_CLOSE, attack, broken } = require("../docs/attack.js");
const access = require("../scans/access.json");
const nokey = require("../scans/nokey.json");
const problems = require("../problems.json").problems.map((p) => p.id);

const sides = { before: new Set(problems), after: new Set() };
const says = (side, who, goal) => attack(sides[side], who)[goal].answer;

for (const side of ["before", "after"]) {
  test(`the page agrees with the real tests: ${side}`, () => {
    const real = (answer) => (answer === "there is no key" ? "no" : answer);
    assert.equal(says(side, "stranger", "read"), nokey[side].visitor_reads);
    assert.equal(says(side, "code", "read"), real(access[side].code_reads));
    assert.equal(says(side, "trick", "read"), access[side].stolen_key);
    assert.equal(says(side, "server", "read"), access[side].server_reads);
    assert.equal(says(side, "server", "account"), access[side].server_makes_users);
    assert.equal(says(side, "server", "lose"), access[side].brought_back === "yes" ? "no" : "yes");
    assert.equal(says(side, "stranger", "listen"), nokey[side].plain_connection);
    assert.equal(says(side, "server", "unseen"), access[side].alarm === "yes" ? "no" : "yes");
  });
}

function* closeSome(count, from = 0, closed = []) {
  if (closed.length === count) { yield closed; return; }
  for (let i = from; i < problems.length; i++) yield* closeSome(count, i + 1, [...closed, problems[i]]);
}

test("only one choice wins the challenge, and it is the top of the ranking", () => {
  const winners = [...closeSome(MAY_CLOSE)].filter((closed) => !broken(new Set(problems.filter((p) => !closed.includes(p)))).length);
  assert.deepEqual(winners, [problems.slice(0, MAY_CLOSE)]);
  for (const closed of closeSome(MAY_CLOSE - 1)) assert.ok(broken(new Set(problems.filter((p) => !closed.includes(p)))).length);
});

test("closing a door never helps an attacker", () => {
  const worth = { no: 0, maybe: 1, yes: 2 };
  for (let mask = 0; mask < 1 << problems.length; mask++) {
    const open = new Set(problems.filter((_, i) => mask & (1 << i)));
    for (const { id: who } of ATTACKERS) {
      const now = attack(open, who);
      assert.deepEqual(Object.keys(now).sort(), GOALS.map((g) => g.id).sort());
      for (const door of open) {
        const fewer = attack(new Set([...open].filter((d) => d !== door)), who);
        for (const { id } of GOALS) assert.ok(worth[fewer[id].answer] <= worth[now[id].answer], `${who} ${id} without ${door}`);
      }
    }
  }
});
