"use strict";

const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const { sha256 } = require("../js/sha256.js");

const tests = [
    ["Empty string", Buffer.from("")],
    ["ABC", Buffer.from("abc")],
    ["UTF-8", Buffer.from("Grüße aus Hattingen – 日本語")],
    ["1 million characters", Buffer.alloc(1000000, 0x61)],
    ["All byte values", Buffer.from(Array.from({length: 256}, (_, i) => i))]
];

for (const size of [
    1, 55, 56, 57, 63, 64, 65,
    127, 128, 129, 255, 256,
    4096, 65536, 1048576
]) {
    tests.push([`Random ${size} bytes`, crypto.randomBytes(size)]);
}

let passed = 0;

for (const [name, data] of tests) {
    const expected = crypto.createHash("sha256").update(data).digest("hex");
    const actual = sha256(data);

    assert.equal(actual, expected, `SHA256 mismatch: ${name}`);
    console.log(`PASS  ${name}`);
    passed++;
}

console.log(`\nSHA256 validation: ${passed}/${tests.length} PASS`);
