// What does an attacker get, with these doors open? No page needed, so it can be tested alone.
// The answers were compared with the real tests on the stand-ins for AWS: see tests/attack.test.js.

const ATTACKERS = [
  { id: "stranger", name: "A stranger", about: "Only has the internet." },
  { id: "code", name: "Someone who saw the code", about: "A former developer, or a thief with a copy." },
  { id: "trick", name: "Someone who tricks the website", about: "Makes the server open an address of their choice." },
  { id: "server", name: "Someone inside the server", about: "Has taken over the web server itself." },
];

const GOALS = [
  { id: "read", name: "Read the invoices" },
  { id: "lose", name: "Destroy the invoices" },
  { id: "account", name: "Take over the account" },
  { id: "carry", name: "Carry the data out" },
  { id: "listen", name: "Listen in on the way" },
  { id: "unseen", name: "Stay unnoticed" },
];

// open: a Set with the ids of the open doors. who: the id of an attacker.
// Every answer is "yes", "maybe" or "no", with the reason.
function attack(open, who) {
  const inside = who === "server";
  // The simple request also shows the start script of the server, and the key is in there.
  const codeKey = open.has("key-in-code") && (who === "code" || inside || (who === "trick" && open.has("easy-keys")));
  const serverKey = who === "trick" && open.has("easy-keys");
  const boss = (inside || serverKey) && open.has("admin-server");
  const guessing = !inside && open.has("open-login");
  const got = {};
  const say = (goal, answer, why) => { got[goal] = { answer, why }; };

  if (open.has("public-invoices")) say("read", "yes", "They only need the address of a file.");
  else if (codeKey) say("read", "yes", "The key in the code opens the storage.");
  else if (serverKey) say("read", "yes", "The server hands over its key, and that key opens the storage.");
  else if (inside) say("read", "yes", "The website has to read invoices, so whoever controls it can too.");
  else if (guessing) say("read", "maybe", "Only if they guess or steal the login of the server.");
  else say("read", "no", "The storage is closed, and there is no key to find.");

  if (boss) say("lose", "yes", "They may delete everything, old versions too.");
  else if ((codeKey || serverKey || inside) && open.has("no-way-back")) say("lose", "yes", "They write over an invoice, and there is no older version.");
  else if (guessing && (open.has("no-way-back") || open.has("admin-server"))) say("lose", "maybe", "Only if they get into the server first.");
  else if (codeKey || serverKey || inside) say("lose", "no", "They can write over an invoice, but the old version comes back.");
  else say("lose", "no", "They have no key that can change anything.");

  if (boss) say("account", "yes", "The server may do everything, so now they may too.");
  else if (guessing && open.has("admin-server")) say("account", "maybe", "Only if they get into the server first. Then everything is theirs.");
  else if (inside || serverKey) say("account", "no", "The server may only read and save invoices.");
  else say("account", "no", "Nothing they have gives rights in the account.");

  if (got.read.answer === "no") say("carry", "no", "There is nothing to carry.");
  else if (got.read.answer === "maybe") say("carry", "maybe", "Only if they get in first.");
  else if (!inside || open.has("public-invoices") || codeKey) say("carry", "yes", "They download the files straight from the storage.");
  else if (open.has("everything-out")) say("carry", "yes", "The server may send anything to anywhere.");
  else say("carry", "maybe", "Only slowly, hidden in name lookups. GuardDuty looks for that.");

  if (open.has("readable-traffic")) say("listen", "yes", "On the same Wi-Fi as a visitor, they can read along.");
  else say("listen", "no", "Everything on the way is encrypted.");

  if (open.has("no-logs")) say("unseen", "yes", "Nothing is written down. Nobody would ever know.");
  else say("unseen", "no", "Every opened invoice is written down, and nobody can delete that for 30 days.");
  return got;
}

// The challenge: with only four doors closed, nobody outside reads the invoices, and nobody gets the account.
const MAY_CLOSE = 4;

function broken(open) {
  const wins = [];
  for (const who of ATTACKERS) {
    const got = attack(open, who.id);
    if (who.id !== "server" && got.read.answer === "yes") wins.push({ who, goal: "read", why: got.read.why });
    if (got.account.answer === "yes") wins.push({ who, goal: "account", why: got.account.why });
  }
  return wins;
}

if (typeof module !== "undefined") module.exports = { ATTACKERS, GOALS, MAY_CLOSE, attack, broken };
