import { test } from "node:test";
import assert from "node:assert/strict";
import { readChatStream } from "../src/chatStream.js";

function body(text) {
  const bytes = new TextEncoder().encode(text);
  return new ReadableStream({
    start(controller) {
      for (const byte of bytes) controller.enqueue(Uint8Array.of(byte));
      controller.close();
    },
  });
}

test("fragmented UTF-8 status, deltas and final metadata without a newline", async () => {
  const output = [];
  await readChatStream(body('data: {"type":"status","message":"Working"}\r\n\r\n' +
    'data: {"type":"delta","text":"Hi"}\n\ndata:{"type":"delta","text":" 👋"}\n' +
    'data: {"type":"metadata","answer":"Hi 👋","saved":true}'),
    value => output.push(value), result => output.push(result.saved), status => output.push(status));
  assert.deepEqual(output, ["Working", "Hi", "Hi 👋", true]);
});

test("partial or malformed responses do not report success", async () => {
  for (const input of ["", "data: {bad}", 'data: {"type":"delta","text":"partial"}']) {
    await assert.rejects(readChatStream(body(input), () => {}, () => assert.fail()), /Invalid|interrupted/);
  }
});

test("legacy chunks replace the running answer", async () => {
  const output = [];
  await readChatStream(body('data:{"type":"chunk","text":"A"}\ndata:{"type":"chunk","text":"AB"}\ndata:{"type":"metadata"}'),
    text => output.push(text), () => {});
  assert.deepEqual(output, ["A", "AB"]);
});
