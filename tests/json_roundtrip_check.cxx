// Round-trip check for the JSON reader/writer used to forward executeMethod arguments.
// Regression for the lossy re-serialiser that turned nested objects and arrays into null,
// which made GetSelectedContent([{type:"text"}]) indistinguishable from an unsupported type.
#include "json_mini.hxx"

#include <iostream>
#include <string>

namespace
{
int failures = 0;

void check(bool condition, const std::string& what)
{
    if (!condition)
    {
        std::cerr << "json_roundtrip_check: failed: " << what << '\n';
        ++failures;
    }
}

void roundTrip(const std::string& text)
{
    pluginhost::JsonValue value;
    if (!pluginhost::parseJson(text, value))
    {
        check(false, "did not parse: " + text);
        return;
    }
    const std::string encoded = pluginhost::encodeJson(value);
    pluginhost::JsonValue again;
    if (!pluginhost::parseJson(encoded, again))
    {
        check(false, "encoded text is not valid JSON: " + encoded);
        return;
    }
    check(pluginhost::encodeJson(again) == encoded, "round trip is not stable: " + text + " -> " + encoded);
}
}

int main()
{
    using pluginhost::JsonValue;

    // The exact shape the executeMethod seam forwards.
    roundTrip(R"([{"type":"text"}])");
    roundTrip(R"([{"type":"html"},{"nested":{"a":[1,2,{"b":null}]}}])");

    // A nested object must survive instead of becoming null.
    JsonValue args;
    check(pluginhost::parseJson(R"([{"type":"text"}])", args), "parse the GetSelectedContent argument");
    check(args.isArray() && args.array.size() == 1, "one argument");
    const JsonValue* prop = args.array.empty() ? nullptr : &args.array[0];
    check(prop && prop->isObject(), "the argument is an object, not null");
    const JsonValue* type = prop ? prop->get("type") : nullptr;
    check(type && type->isString() && type->str == "text", "the requested type survives");

    // Scalars, escapes, empty containers and nulls.
    roundTrip("[]");
    roundTrip("{}");
    roundTrip("null");
    roundTrip("true");
    roundTrip("false");
    roundTrip("0");
    roundTrip("-1.5e10");
    roundTrip(R"("quote \" backslash \\ newline \n tab \t")");
    roundTrip(R"([[],{},[[[]]],[{}]])");

    // Object keys are ordered, so a round trip is deterministic rather than input-preserving.
    JsonValue ordered;
    check(pluginhost::parseJson(R"({"b":2,"a":1})", ordered), "parse an object");
    check(pluginhost::encodeJson(ordered) == R"({"a":1,"b":2})", "object members are emitted in key order");

    if (failures != 0)
        return 1;
    std::cout << "json_roundtrip_check: PASS\n";
    return 0;
}
