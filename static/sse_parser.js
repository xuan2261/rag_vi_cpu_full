(function (root, factory) {
    const api = factory();
    if (typeof module === "object" && module.exports) {
        module.exports = api;
    }
    root.createSSEParser = api.createSSEParser;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    function createSSEParser(onEvent) {
        const decoder = new TextDecoder();
        let buffer = "";

        function dispatch(record) {
            const data = record
                .split(/\r?\n/)
                .filter((line) => line.startsWith("data:"))
                .map((line) => line.slice(5).replace(/^ /, ""))
                .join("\n");
            if (data) {
                onEvent(JSON.parse(data));
            }
        }

        function drain(final = false) {
            const records = buffer.split(/\r?\n\r?\n/);
            buffer = records.pop() || "";
            for (const record of records) {
                dispatch(record);
            }
            if (final && buffer.trim()) {
                dispatch(buffer);
                buffer = "";
            }
        }

        return {
            push(bytes) {
                buffer += decoder.decode(bytes, { stream: true });
                drain();
            },
            finish() {
                buffer += decoder.decode();
                drain(true);
            },
        };
    }

    return { createSSEParser };
});
