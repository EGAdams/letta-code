// Whether two TypeScript or JavaScript files say the same thing, however they are laid out:
//     node same_code.mjs <typescript.js> <one> <other>
// The commit hook reformats compiled files, so quotes, spaces, semicolons, commas before a closing bracket and
// comments do not count. Everything else does.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const [compiler, ...files] = process.argv.slice(2);
const ts = createRequire(import.meta.url)(compiler);
const K = ts.SyntaxKind;
const closing = new Set([K.CloseBraceToken, K.CloseParenToken, K.CloseBracketToken, K.GreaterThanToken]);

function tokens(file) {
  const text = readFileSync(file, "utf8");
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
  const out = [];
  const visit = (node) => {
    const children = node.getChildren(source);
    if (children.length) return children.forEach(visit);
    if (node.kind === K.EndOfFileToken || node.kind === K.SemicolonToken || node.kind === K.SyntaxList) return;
    if (closing.has(node.kind) && out.at(-1) === `${K.CommaToken} ,`) out.pop();
    const said = ts.isStringLiteral(node) ? JSON.stringify(node.text) : node.getText(source);
    // A union or an intersection may start with its own separator when it is on several lines.
    if ((said === "|" || said === "&") && /(?:[=(:<,[|&]|=>|extends|\?)$/.test(out.at(-1) ?? "")) return;
    out.push(`${node.kind} ${said}`);
  };
  visit(source);
  return out;
}

const [one, other] = files.map(tokens);
const at = one.findIndex((token, i) => token !== other[i]);
if (one.length !== other.length || at !== -1) {
  console.error(`${files[1]} differs from a fresh build at token ${at === -1 ? Math.min(one.length, other.length) : at}`);
  process.exit(1);
}
