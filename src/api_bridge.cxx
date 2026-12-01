// Native side of the Api shim (stage 5). Each name below is one native operation;
// api_shim.js maps the ten public Api methods onto these operations.
//   calc.activeSheetName            () -> "Sheet1"
//   calc.getRange                   (sheet, addr) -> [[...]]
//   calc.setRange                   (sheet, addr, rows[, expand]) -> true
//       expand = true with a 1x1 rows value fills the whole range with that value (ONLYOFFICE SetValue of a scalar).
//       Otherwise rows is written from the top-left cell of the range, cut to the range size.
//       null becomes an empty cell; a boolean is refused.
//   writer.paragraphCount           () -> n
//   writer.paragraphText            (index) -> "..."
//   writer.appendText               (text, paragraphIndex) -> true   (ApiParagraph.AddText: appends at the END of
//                                    that paragraph; the name is kept for tests/test_api_shim.js)
// calc.getRange and calc.setRange refuse a range of more than kMaxRangeCells cells.
// Errors are thrown as std::runtime_error and surface as JS TypeError.
//
// Draft: not compiled. Verify the UNO calls against the LibreOffice SDK headers.

#include "bridge_native.hxx" // utf8ToOUString (SDK-safe std::string -> OUString)
#include "json_mini.hxx"
#include "host_service.hxx"

#include <com/sun/star/container/XEnumerationAccess.hpp>
#include <com/sun/star/container/XEnumeration.hpp>
#include <com/sun/star/container/XNamed.hpp>
#include <com/sun/star/text/XTextCursor.hpp>
#include <com/sun/star/frame/XController.hpp>
#include <com/sun/star/frame/XDesktop.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/lang/XMultiComponentFactory.hpp>
#include <com/sun/star/sheet/XCalculatable.hpp>
#include <com/sun/star/sheet/XCellRangeAddressable.hpp>
#include <com/sun/star/table/CellRangeAddress.hpp>
#include <com/sun/star/sheet/XSpreadsheet.hpp>
#include <com/sun/star/sheet/XSpreadsheetDocument.hpp>
#include <com/sun/star/sheet/XSpreadsheets.hpp>
#include <com/sun/star/sheet/XSpreadsheetView.hpp>
#include <com/sun/star/table/XCellRange.hpp>
#include <com/sun/star/sheet/XCellRangeData.hpp>
#include <com/sun/star/text/XText.hpp>
#include <com/sun/star/text/XTextDocument.hpp>
#include <com/sun/star/text/XTextRange.hpp>
#include <com/sun/star/text/XTextViewCursorSupplier.hpp>
#include <com/sun/star/text/XTextViewCursor.hpp>
#include <com/sun/star/document/XUndoManager.hpp>
#include <com/sun/star/document/XUndoManagerSupplier.hpp>
#include <com/sun/star/document/XUndoAction.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/util/XModifiable.hpp>
#include <com/sun/star/lang/XServiceInfo.hpp>
#include <com/sun/star/uno/Exception.hpp>
#include <com/sun/star/uno/XComponentContext.hpp>
#include <cppuhelper/implbase1.hxx>
#include <rtl/ustring.hxx>
#include <algorithm>
#include <sstream>
#include <stdexcept>
#include <vector>

namespace pluginhost
{
// Defined in command_engine.cxx. Set for the command currently running on the main thread.
extern std::string g_sessionKey;

using css::uno::Any;
using css::uno::Reference;
using css::uno::Sequence;
using css::uno::UNO_QUERY;
using css::uno::UNO_QUERY_THROW;
using css::uno::XInterface;

namespace
{
// LibreOffice 25.2 writes made through XCellRangeData::setDataArray leave an undo action on the
// stack that consumes one Undo step but does not revert the values (measured: setDataArray 2x2,
// um.undo() marks redo possible while A1 keeps the new value). calc.setRange therefore captures the
// previous block and pushes its own undo action; its undo()/redo() call setDataArray, which writes
// correctly (only the undo *recording* is broken, not the write path).
typedef cppu::WeakImplHelper1<css::document::XUndoAction> RangeUndoBase;

class RangeUndoAction final : public RangeUndoBase
{
public:
    RangeUndoAction(const Reference<css::sheet::XCellRangeData>& data,
                    Sequence<Sequence<Any>> before, Sequence<Sequence<Any>> after)
        : m_data(data), m_before(std::move(before)), m_after(std::move(after))
    {
    }

    rtl::OUString SAL_CALL getTitle() override { return rtl::OUString("Plugin range write"); }

    void SAL_CALL undo() override { m_data->setDataArray(m_before); }
    void SAL_CALL redo() override { m_data->setDataArray(m_after); }

private:
    Reference<css::sheet::XCellRangeData> m_data;
    Sequence<Sequence<Any>> m_before;
    Sequence<Sequence<Any>> m_after;
};

// The document bound to this page session. Commands must not follow whichever document is current.
Reference<css::frame::XModel> sessionModel()
{
    Reference<css::frame::XModel> model = HostService::instance().modelFor(g_sessionKey);
    if (!model.is())
        throw std::runtime_error("no document for this plugin session");
    return model;
}

Reference<css::sheet::XSpreadsheet> sheetByName(const std::string& name)
{
    Reference<css::sheet::XSpreadsheetDocument> doc(sessionModel(), UNO_QUERY_THROW);
    Reference<css::sheet::XSpreadsheets> sheets = doc->getSheets();
    const rtl::OUString ou = utf8ToOUString(name);
    if (!sheets->hasByName(ou))
        throw std::runtime_error("no sheet named " + name);
    return Reference<css::sheet::XSpreadsheet>(sheets->getByName(ou), UNO_QUERY_THROW);
}

Reference<css::table::XCellRange> rangeOf(const std::string& sheetName, const std::string& addr)
{
    Reference<css::sheet::XSpreadsheet> sheet = sheetByName(sheetName);
    return Reference<css::table::XCellRange>(sheet->getCellRangeByName(utf8ToOUString(addr)), UNO_QUERY_THROW);
}

std::string quoteJson(const std::string& s)
{
    return "\"" + jsonEscape(s) + "\"";
}

// Largest range (in cells) that calc.getRange and calc.setRange accept. A range such as A1:XFD1048576 has 17 billion
// cells, and getDataArray on it would allocate gigabytes.
const sal_Int64 kMaxRangeCells = 1000000;

struct RangeSize
{
    sal_Int32 rows;
    sal_Int32 cols;
};

// Size of a range from its address, checked before any data is read or written.
RangeSize checkedRangeSize(const Reference<css::table::XCellRange>& range)
{
    Reference<css::sheet::XCellRangeAddressable> addressable(range, UNO_QUERY_THROW);
    const css::table::CellRangeAddress a = addressable->getRangeAddress();
    const sal_Int64 rows = static_cast<sal_Int64>(a.EndRow) - a.StartRow + 1;
    const sal_Int64 cols = static_cast<sal_Int64>(a.EndColumn) - a.StartColumn + 1;
    if (rows <= 0 || cols <= 0 || rows * cols > kMaxRangeCells)
        throw std::runtime_error("range is too large: more than " + std::to_string(kMaxRangeCells) + " cells");
    RangeSize size;
    size.rows = static_cast<sal_Int32>(rows);
    size.cols = static_cast<sal_Int32>(cols);
    return size;
}

// JSON scalar -> UNO Any for XCellRangeData. null is an empty cell (an empty string); a boolean is refused because
// setDataArray takes only numbers and strings.
Any anyFromJson(const JsonValue& v)
{
    switch (v.kind)
    {
    case JsonValue::Kind::Number: return Any(v.number);
    case JsonValue::Kind::String: return Any(utf8ToOUString(v.str));
    case JsonValue::Kind::Null: return Any(::rtl::OUString());
    default: throw std::runtime_error("a cell value must be a number, a string or null");
    }
}

std::string jsonFromAny(const Any& a)
{
    double d = 0.0;
    if (a >>= d)
        return formatJsonNumber(d); // locale independent; NaN and infinity become null
    rtl::OUString ou;
    if (a >>= ou)
        return quoteJson(ou.toUtf8().getStr());
    return "null";
}

Reference<css::text::XText> writerBody()
{
    Reference<css::text::XTextDocument> doc(sessionModel(), UNO_QUERY_THROW);
    return doc->getText();
}

// Paragraphs of the body, as text ranges (XEnumerationAccess yields paragraphs).
std::vector<Reference<css::text::XTextRange>> writerParagraphs()
{
    std::vector<Reference<css::text::XTextRange>> out;
    Reference<css::container::XEnumerationAccess> access(writerBody(), UNO_QUERY_THROW);
    Reference<css::container::XEnumeration> en = access->createEnumeration();
    while (en->hasMoreElements())
    {
        // The body enumeration also yields text tables, which are not paragraphs (null deref before).
        Reference<css::lang::XServiceInfo> info(en->nextElement(), UNO_QUERY);
        if (info.is() && info->supportsService("com.sun.star.text.Paragraph"))
            out.push_back(Reference<css::text::XTextRange>(info, UNO_QUERY));
    }
    return out;
}
}

// Function-try-block: one top-level handler for every UNO call below. A css::uno::Exception does not derive from
// std::exception, so it is turned into a std::runtime_error carrying the UNO message. The caller is reached from C
// code (QuickJS native function) and must see an ordinary C++ exception.
std::string nativeCall(const std::string& sessionKey, const std::string& name, const std::string& argsJson)
try
{
    g_sessionKey = sessionKey;
    JsonValue args;
    if (!parseJson(argsJson, args) || !args.isArray())
        throw std::runtime_error("arguments must be a JSON array");
    auto str = [&](size_t i) -> std::string {
        if (i >= args.array.size() || !args.array[i].isString())
            throw std::runtime_error("argument " + std::to_string(i) + " must be a string");
        return args.array[i].str;
    };

    if (name == "calc.activeSheetName")
    {
        Reference<css::frame::XModel> model = sessionModel();
        Reference<css::sheet::XSpreadsheetView> view(model->getCurrentController(), UNO_QUERY_THROW);
        Reference<css::sheet::XSpreadsheet> sheet(view->getActiveSheet(), UNO_QUERY_THROW);
        Reference<css::container::XNamed> named(sheet, UNO_QUERY_THROW);
        return quoteJson(named->getName().toUtf8().getStr());
    }

    if (name == "calc.getRange")
    {
        Reference<css::table::XCellRange> range = rangeOf(str(0), str(1));
        checkedRangeSize(range); // refuse a huge range before getDataArray allocates it
        Reference<css::sheet::XCellRangeData> data(range, UNO_QUERY_THROW);
        const Sequence<Sequence<Any>> rows = data->getDataArray();
        std::string out = "[";
        for (sal_Int32 r = 0; r < rows.getLength(); ++r)
        {
            if (r)
                out += ",";
            out += "[";
            for (sal_Int32 c = 0; c < rows[r].getLength(); ++c)
            {
                if (c)
                    out += ",";
                out += jsonFromAny(rows[r][c]);
            }
            out += "]";
        }
        return out + "]";
    }

    if (name == "calc.setRange")
    {
        if (args.array.size() < 3 || !args.array[2].isArray())
            throw std::runtime_error("setRange needs (sheet, addr, rows)");
        const JsonValue& jrows = args.array[2];
        Reference<css::table::XCellRange> range = rangeOf(str(0), str(1));
        const RangeSize size = checkedRangeSize(range);
        const bool expand = args.array.size() > 3 && args.array[3].kind == JsonValue::Kind::Bool && args.array[3].boolean;

        // Shape of the data: a scalar is repeated over the whole range; other data is cut to the range size, and
        // anything smaller than the range is written from its top-left cell (the rest of the range is left alone).
        size_t width = 0;
        for (size_t r = 0; r < jrows.array.size(); ++r)
        {
            if (!jrows.array[r].isArray())
                throw std::runtime_error("rows must be arrays");
            if (jrows.array[r].array.size() > width)
                width = jrows.array[r].array.size();
        }
        if (jrows.array.empty() || width == 0)
            return "true"; // nothing to write
        const bool fill = expand && jrows.array.size() == 1 && width == 1;
        const sal_Int32 nRows = fill ? size.rows : static_cast<sal_Int32>(std::min<size_t>(jrows.array.size(), size.rows));
        const sal_Int32 nCols = fill ? size.cols : static_cast<sal_Int32>(std::min<size_t>(width, size.cols));

        Sequence<Sequence<Any>> rows(nRows);
        for (sal_Int32 r = 0; r < nRows; ++r)
        {
            const JsonValue& jrow = jrows.array[fill ? 0 : static_cast<size_t>(r)];
            Sequence<Any> row(nCols);
            for (sal_Int32 c = 0; c < nCols; ++c)
            {
                const size_t src = fill ? 0 : static_cast<size_t>(c);
                row[c] = src < jrow.array.size() ? anyFromJson(jrow.array[src]) : Any(::rtl::OUString());
            }
            rows[r] = row;
        }
        Reference<css::table::XCellRange> target
            = (nRows == size.rows && nCols == size.cols) ? range : range->getCellRangeByPosition(0, 0, nCols - 1, nRows - 1);
        Reference<css::sheet::XCellRangeData> data(target, UNO_QUERY_THROW);
        // Undo contract (see RangeUndoAction): capture the block being replaced and record our own
        // action. Inside an undo context (opened by CommandEngine::run) this keeps the whole command
        // as one undoable step; outside one, addUndoAction still puts the revert on the stack.
        const Sequence<Sequence<Any>> before = data->getDataArray();
        data->setDataArray(rows);
        try
        {
            Reference<css::document::XUndoManagerSupplier> undoSupplier(sessionModel(), UNO_QUERY);
            if (undoSupplier.is())
                undoSupplier->getUndoManager()->addUndoAction(new RangeUndoAction(data, before, rows));
        }
        catch (...)
        {
            // The write stands even if the undo bookkeeping fails.
        }
        return "true";
    }

    if (name == "writer.paragraphCount")
        return std::to_string(writerParagraphs().size());

    if (name == "writer.paragraphText")
    {
        if (args.array.empty() || args.array[0].kind != JsonValue::Kind::Number)
            throw std::runtime_error("paragraphText needs an index");
        const auto paras = writerParagraphs();
        const double n = args.array[0].number;
        if (!(n >= 0.0) || n >= static_cast<double>(paras.size())) // also rejects NaN; the cast below is then defined
            throw std::runtime_error("paragraph index out of range");
        const size_t i = static_cast<size_t>(n);
        return quoteJson(paras[i]->getString().toUtf8().getStr());
    }

    if (name == "writer.appendText")
    {
        // ONLYOFFICE ApiParagraph.AddText appends at the END of the paragraph. A cursor made from the paragraph itself
        // would sit at its start (unotext.cxx createTextCursorByRange), so the cursor is made from the paragraph's end.
        if (args.array.size() < 2 || args.array[1].kind != JsonValue::Kind::Number)
            throw std::runtime_error("appendText needs (text, paragraphIndex)");
        const auto paras = writerParagraphs();
        const double n = args.array[1].number;
        if (!(n >= 0.0) || n >= static_cast<double>(paras.size()))
            throw std::runtime_error("paragraph index out of range");
        Reference<css::text::XTextRange> end = paras[static_cast<size_t>(n)]->getEnd();
        Reference<css::text::XText> body = writerBody();
        Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(end);
        if (!cursor.is())
            throw std::runtime_error("cannot make a cursor at the end of the paragraph");
        // insertString takes an XTextRange. The implicit Reference<XTextCursor> -> Reference<XTextRange> up-cast exists
        // only in internal builds, so query explicitly.
        body->insertString(Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW), utf8ToOUString(str(0)), false);
        return "true";
    }

    throw std::runtime_error("unknown native operation: " + name);
}
catch (const css::uno::Exception& e)
{
    throw std::runtime_error(std::string("UNO error: ")
                             + ::rtl::OUStringToOString(e.Message, RTL_TEXTENCODING_UTF8).getStr());
}

// Undo helpers used by CommandEngine. One command = one undo context with a unique title,
// so any number of native calls inside it revert with a single Undo. The unique title also
// removes the need to count undo actions (which stops growing at the undo limit).
namespace
{
int g_commandSeq = 0;
std::string g_commandTitle;
}

void beginUndoContext()
{
    g_commandTitle = "Plugin command #" + std::to_string(++g_commandSeq);
    try
    {
        Reference<css::document::XUndoManagerSupplier> supplier(sessionModel(), UNO_QUERY);
        if (supplier.is())
            supplier->getUndoManager()->enterUndoContext(utf8ToOUString(g_commandTitle));
    }
    catch (...)
    {
        g_commandTitle.clear();
    }
}

// rollback = true: the command failed, revert whatever it changed (if it changed anything).
void endUndoContext(bool rollback)
{
    if (g_commandTitle.empty())
        return;
    try
    {
        Reference<css::document::XUndoManagerSupplier> supplier(sessionModel(), UNO_QUERY);
        if (!supplier.is())
            return;
        Reference<css::document::XUndoManager> um = supplier->getUndoManager();
        um->leaveUndoContext(); // an empty context is dropped by LibreOffice
        if (rollback && um->isUndoPossible()
            && um->getCurrentUndoActionTitle() == utf8ToOUString(g_commandTitle))
            um->undo();
    }
    catch (...)
    {
    }
    g_commandTitle.clear();
}

void lockActiveDocument(bool lock)
{
    // The unlock goes to the model that was locked, not to whatever is active by then, and only if the lock worked.
    static Reference<css::frame::XModel> lockedModel;
    try
    {
        if (lock)
        {
            Reference<css::frame::XModel> model = sessionModel();
            model->lockControllers();
            lockedModel = model;
        }
        else if (lockedModel.is())
        {
            Reference<css::frame::XModel> model = lockedModel;
            lockedModel.clear();
            model->unlockControllers();
        }
    }
    catch (...)
    {
    }
}

void recalculateActiveDocument()
{
    try
    {
        Reference<css::sheet::XCalculatable> calc(sessionModel(), UNO_QUERY);
        if (calc.is())
            // calculate() recalculates only dirty cells (XCalculatable.idl). calculateAll() would recalculate every
            // cell of the document after each plugin command, which is needlessly slow on large documents.
            calc->calculate();
    }
    catch (...)
    {
    }
}
}

namespace pluginhost
{
// Root object of a bridge session: the active document, or null when there is none.
css::uno::Reference<css::uno::XInterface> activeDocumentRoot()
{
    try
    {
        return css::uno::Reference<css::uno::XInterface>(sessionModel());
    }
    catch (...)
    {
        return css::uno::Reference<css::uno::XInterface>();
    }
}
}
