// Only parse files produced by ResHub. Do not render embedded HTML or external relationships.
export async function officePreview(blob) {
  const { unzipSync, strFromU8 } = await import("fflate");
  const parts = unzipSync(new Uint8Array(await blob.arrayBuffer()), {
    filter: part => /^(word\/document|ppt\/slides\/slide\d+|xl\/worksheets\/sheet1)\.xml$/.test(part.name)
      && part.originalSize <= 2000000,
  });
  const lines = [];
  for (const key of Object.keys(parts).sort((a,b) => a.localeCompare(b, "en", { numeric: true }))) {
    const xml = new DOMParser().parseFromString(strFromU8(parts[key]), "application/xml");
    if (key.startsWith("ppt")) lines.push("Slide " + key.match(/\d+/)[0]);
    const sheet = key.startsWith("xl");
    for (const row of xml.getElementsByTagNameNS("*", sheet ? "row" : "p")) {
      const text = Array.from(row.getElementsByTagNameNS("*", "t"), node => node.textContent);
      if (text.length) lines.push(text.join(sheet ? "  ·  " : ""));
    }
  }
  if (!lines.length) throw new Error("No preview available. Download the file to open it.");
  return lines.join("\n\n");
}
