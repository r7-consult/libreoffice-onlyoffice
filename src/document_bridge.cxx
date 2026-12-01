#include "document_bridge.hxx"

#include "bridge_native.hxx" // utf8ToOUString (SDK-safe std::string -> OUString)
#include "host_service.hxx"
#include "json_mini.hxx"
#include "log.hxx"

#include <com/sun/star/frame/Desktop.hpp>
#include <com/sun/star/frame/XController.hpp>
#include <com/sun/star/frame/XDesktop.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/text/XTextViewCursorSupplier.hpp>
#include <com/sun/star/text/XTextViewCursor.hpp>
#include <com/sun/star/text/XWordCursor.hpp>
#include <com/sun/star/lang/XMultiComponentFactory.hpp>
#include <com/sun/star/uno/Exception.hpp>
#include <com/sun/star/uno/Reference.hxx>
#include <rtl/ustring.hxx>

#include <stdexcept>

namespace pluginhost
{
using css::uno::Reference;
using css::uno::UNO_QUERY;

namespace
{
// The Writer view cursor of the document bound to this page session.
Reference<css::text::XTextViewCursor> writerCursor(const std::string& sessionKey)
{
    Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
    if (!model.is())
        throw std::runtime_error("no document for this plugin session");
    Reference<css::frame::XController> controller = model->getCurrentController();
    Reference<css::text::XTextViewCursorSupplier> supplier(controller, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("active document is not a text document");
    Reference<css::text::XTextViewCursor> cursor(supplier->getViewCursor(), UNO_QUERY);
    if (!cursor.is())
        throw std::runtime_error("no view cursor");
    return cursor;
}

std::string argString(const JsonValue& args, size_t index)
{
    if (!args.isArray() || index >= args.array.size() || !args.array[index].isString())
        throw std::runtime_error("expected string argument");
    return args.array[index].str;
}

// A word cursor anchored at the caret, cloned from the view cursor so moving it does not
// hijack the user's selection. Throws when the document has no text (e.g. Calc), matching
// the documented Writer-only behavior of GetSelectedText.
Reference<css::text::XWordCursor> wordCursorAtCaret(const std::string& sessionKey)
{
    Reference<css::text::XTextViewCursor> view = writerCursor(sessionKey);
    Reference<css::text::XTextRange> caret(view, UNO_QUERY);
    if (!caret.is())
        throw std::runtime_error("view cursor is not a text range");
    Reference<css::text::XTextCursor> cloned = view->getText()->createTextCursorByRange(caret);
    if (!cloned.is())
        throw std::runtime_error("cannot clone a cursor at the caret");
    Reference<css::text::XWordCursor> word(cloned, UNO_QUERY);
    if (!word.is())
        throw std::runtime_error("cloned cursor does not support word navigation");
    return word;
}
}

// Function-try-block: a css::uno::Exception does not derive from std::exception, so it is converted here to a
// std::runtime_error that the caller (reached from C code) can handle.
std::string callDocumentMethod(const std::string& sessionKey, const std::string& name, const std::string& argsJson)
try
{
    JsonValue args;
    if (!parseJson(argsJson, args))
        throw std::runtime_error("arguments are not valid JSON");

    if (name == "GetSelectedText")
    {
        Reference<css::text::XTextViewCursor> cursor = writerCursor(sessionKey);
        return "\"" + jsonEscape(cursor->getString().toUtf8().getStr()) + "\"";
    }
    if (name == "PasteText")
    {
        const std::string text = argString(args, 0);
        Reference<css::text::XTextViewCursor> cursor = writerCursor(sessionKey);
        // setString replaces the selection, or inserts at the caret when nothing is selected.
        cursor->setString(utf8ToOUString(text));
        return "true";
    }
    if (name == "GetCurrentWord")
    {
        Reference<css::text::XWordCursor> word = wordCursorAtCaret(sessionKey);
        word->gotoStartOfWord(false);
        word->gotoEndOfWord(true);
        return "\"" + jsonEscape(word->getString().toUtf8().getStr()) + "\"";
    }
    if (name == "ReplaceCurrentWord")
    {
        const std::string text = argString(args, 0);
        Reference<css::text::XWordCursor> word = wordCursorAtCaret(sessionKey);
        word->gotoStartOfWord(false);
        word->gotoEndOfWord(true);
        word->setString(utf8ToOUString(text));
        return "true";
    }
#ifdef PH_TEST_HOOKS
    if (name == "LogTest")
    {
        // Test-only: the hello fixture reports its check results through the log file.
        logEvent("plugin-test", argString(args, 0).c_str(), argString(args, 1));
        return "true";
    }
#endif
    throw std::runtime_error("method not supported: " + name);
}
catch (const css::uno::Exception& e)
{
    throw std::runtime_error(std::string("UNO error: ")
                             + ::rtl::OUStringToOString(e.Message, RTL_TEXTENCODING_UTF8).getStr());
}
}
