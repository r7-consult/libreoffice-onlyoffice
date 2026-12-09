// Native operations used by the callCommand Api shim.
//   calc.activeSheetName            () -> "Sheet1"
//   calc.selection                  (sheet) -> [startCol, startRow, endCol, endRow] (zero-based)
//   calc.activeCell                 (sheet) -> [col, row, commandTitle] (zero-based cursor within selection)
//   calc.addComment                 (sheet, addr, commandTitle, text) -> null (native Calc note)
//   calc.iterationBounds            (sheet, addr) -> [startCol, startRow, endCol, endRow] (up to 256 cells)
//   calc.rangeBounds                (sheet, addr) -> [startCol, startRow, endCol, endRow] (read-only, any size)
//   calc.clear                      (sheet, addr) -> true (one cell)
//   calc.getNumberFormat            (sheet, addr) -> format code (one cell)
//   calc.setNumberFormat            (sheet, addr, code) -> true (one cell, the seven pinned date codes
//                                    plus "@" text; MLR-32, MLR-60)
//   calc.setFontName                (sheet, addr, name) -> true (one cell, CharFontName; MLR-59)
//   calc.getRange                   (sheet, addr) -> [[...]]
//   calc.getFormula                 (sheet, addr) -> "=..." | "text" | "42" (one cell, read-only)
//   calc.setRange                   (sheet, addr, rows[, expand]) -> true
//       expand = true with a 1x1 rows value fills the whole range with that value (ONLYOFFICE SetValue of a scalar).
//       Otherwise rows is written from the top-left cell of the range, cut to the range size.
//       null becomes an empty cell; a boolean is refused.
//   writer.paragraphCount           () -> n
//   writer.currentParagraph         () -> n | null (body paragraph that contains the view cursor)
//   writer.selectParagraph          (index) -> true (move the view selection onto that paragraph)
//   writer.paragraphText            (index) -> "..."
//   writer.appendText               (text, paragraphIndex) -> true (append at the end of the indexed paragraph)
//   writer.replaceTextSmart         (strings) -> true (delegates to document_bridge callDocumentMethod
//       "ReplaceTextSmart", the single owner shared with executeMethod("ReplaceTextSmart", ...); MLR-73)
//   writer.insertRunAt              (paragraphIndex, nPos, segments) -> true (insert runs before child nPos; nPos == count appends)
//       A segment is {text, props?} or a control segment {tab:true} / {lineBreak:true}; the same
//       segment model is used by writer.insertRuns and writer.appendParagraph.
//   writer.paragraphChildCount      (paragraphIndex) -> n (run-like portions in the paragraph)
//   writer.paragraphChildText       (paragraphIndex, childIndex) -> "..."
//   writer.removeChild               (paragraphIndex, childIndex) -> true | false (empty that portion's text)
//   writer.clearParagraphChildren    (paragraphIndex) -> true (empty every portion's text)
//   writer.deleteParagraph           (paragraphIndex) -> true | false (delete the paragraph and its mark; false when it is the only paragraph)
//   writer.appendParagraph           (segments, paraProps | null, charProps | null) -> true (append a new body
//       paragraph at the end; paraProps/charProps may be null; charProps are paragraph-wide character
//       properties applied after the runs, so MLR-51)
//   writer.getTextPr                (null | {kind:"paragraph"|"child", index, child?}) -> {bold,italic,fontSize,fontFamily,color,underline,strikeout,doubleStrikeout,caps,smallCaps,spacing}
//   writer.setTextPr                (props) -> true (format the live selection in place with the same keys)
//   writer.setParagraphTextPr       ({kind:"paragraph", index}, props) -> true (paragraph-wide character
//       properties: every run in the paragraph AND its mark; MLR-51)
//   writer.getParaProps             (null | {kind:"paragraph", index}) -> {jc,spacingBefore,spacingAfter,indLeft,indRight,indFirstLine,tabStops?}
//   writer.setParaProps             ({target: null | {kind:"paragraph", index}, props}) -> true
//       props.tabStops is [{pos:<twips>, val:"left"|"center"|"right"|"decimal"}] (Writer ParaTabStops,
//       Position in 1/100 mm); null clears the stops and the read side omits an empty sequence (MLR-54).
//   writer.getStyle                 (name) -> {name,type} | null (type: "paragraph"|"run")
//   writer.createStyle              ({name,type}) -> {name,type} (idempotent; type "paragraph"|"run")
//   writer.setStyleBasedOn          ({name,basedOn}) -> true (basedOn "" clears; must exist)
//   writer.getStyleProps            ({name}) -> {text:{...}, para:{...}}
//   writer.setStyleProps            ({name,text?,para?}) -> true
//   writer.insertText               (text) -> true (replace the session selection or insert at the caret)
//   writer.searchAndReplace         ({searchString, replaceString, matchCase: true}) -> null
//   writer.find                     ({text, matchCase}) -> {first,count,generation} (body-only literal search;
//       appends hits to a command-owned vector, ids never recycle; >kMaxSearchHits throws, never truncates; MLR-66)
//   writer.searchHitText            (id, generation) -> "..." (one hit's text; a stale generation is refused)
//   writer.searchHitSetTextPr       (id, generation, props) -> true (format one hit in place; one Undo)
//   writer.rangeSelect              (paragraphIndex, start, end) -> true (UTF-16 offsets into that paragraph;
//       moves the view selection onto the slice, no edit and no Undo; MLR-67)
//   writer.paragraphRangeText       (paragraphIndex, start, end) -> "..." (the slice's text, read-only)
//   writer.insertTextForm           ({placeholderFromSelection:false, keepSelectedTextInForm}) -> {id,generation}
//       (replace the live Writer selection with an inline text-form content control; placeholderFromSelection:true
//       is refused; keep==false clears the covered text first; one Undo; MLR-67)
//   writer.textFormSetPlaceholder   (id, generation, text) -> true (set the control's own visible text and
//       ShowingPlaceHolder=true; the placeholder IS the control text, not a PlaceholderDocPart; MLR-67)
//   writer.textFormGetPlaceholder   (id, generation) -> "..." (the control's own text)
//   writer.textFormSetKey           (id, generation, key) -> true (write the control's Tag; "" clears; MLR-67)
//   writer.textFormGetKey           (id, generation) -> "..." (read the control's Tag)
// Calc range operations refuse a range of more than kMaxRangeCells cells.
// Errors are thrown as std::runtime_error and surface as JS TypeError.

#include "utf8.hxx" // utf8ToOUString (SDK-safe std::string -> OUString)
#include "writer_cursor.hxx"
#include "document_bridge.hxx"
#include "json_mini.hxx"
#include "host_service.hxx"
#include "log.hxx"

#include <com/sun/star/awt/FontSlant.hpp>
#include <com/sun/star/awt/FontStrikeout.hpp>
#include <com/sun/star/awt/FontUnderline.hpp>
#include <com/sun/star/beans/PropertyState.hpp>
#include <com/sun/star/beans/PropertyValue.hpp>
#include <com/sun/star/beans/XPropertySet.hpp>
#include <com/sun/star/beans/XPropertyState.hpp>
#include <com/sun/star/container/XEnumerationAccess.hpp>
#include <com/sun/star/container/XEnumeration.hpp>
#include <com/sun/star/container/XNamed.hpp>
#include <com/sun/star/container/XNameAccess.hpp>
#include <com/sun/star/container/XNameContainer.hpp>
#include <com/sun/star/text/XTextCursor.hpp>
#include <com/sun/star/text/XParagraphCursor.hpp>
#include <com/sun/star/text/ControlCharacter.hpp>
#include <com/sun/star/frame/XController.hpp>
#include <com/sun/star/frame/XDispatchProvider.hpp>
#include <com/sun/star/frame/XFrame.hpp>
#include <com/sun/star/frame/XStatusListener.hpp>
#include <com/sun/star/frame/XModel2.hpp>
#include <com/sun/star/util/URLTransformer.hpp>
#include <com/sun/star/frame/XDesktop.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/graphic/GraphicProvider.hpp>
#include <com/sun/star/graphic/XGraphic.hpp>
#include <com/sun/star/graphic/XGraphicProvider.hpp>
#include <com/sun/star/io/SequenceInputStream.hpp>
#include <com/sun/star/lang/XMultiComponentFactory.hpp>
#include <com/sun/star/lang/XMultiServiceFactory.hpp>
#include <com/sun/star/sheet/CellFlags.hpp>
#include <com/sun/star/sheet/XArrayFormulaRange.hpp>
#include <com/sun/star/sheet/XCalculatable.hpp>
#include <com/sun/star/sheet/XCellRangeAddressable.hpp>
#include <com/sun/star/sheet/XCellRangesQuery.hpp>
#include <com/sun/star/sheet/XSheetAnnotationAnchor.hpp>
#include <com/sun/star/sheet/XSheetAnnotationsSupplier.hpp>
#include <com/sun/star/sheet/XSheetCellCursor.hpp>
#include <com/sun/star/sheet/XSheetCellRanges.hpp>
#include <com/sun/star/sheet/XSheetOperation.hpp>
#include <com/sun/star/style/ParagraphAdjust.hpp>
#include <com/sun/star/style/XStyle.hpp>
#include <com/sun/star/style/XStyleFamiliesSupplier.hpp>
#include <com/sun/star/style/CaseMap.hpp>
#include <com/sun/star/style/LineSpacing.hpp>
#include <com/sun/star/style/LineSpacingMode.hpp>
#include <com/sun/star/style/TabAlign.hpp>
#include <com/sun/star/style/TabStop.hpp>
#include <com/sun/star/table/CellAddress.hpp>
#include <com/sun/star/table/CellRangeAddress.hpp>
#include <com/sun/star/sheet/XSpreadsheet.hpp>
#include <com/sun/star/sheet/XSpreadsheetDocument.hpp>
#include <com/sun/star/sheet/XSpreadsheets.hpp>
#include <com/sun/star/sheet/XSpreadsheetView.hpp>
#include <com/sun/star/table/XCell.hpp>
#include <com/sun/star/table/XCellRange.hpp>
#include <com/sun/star/sheet/XCellRangeData.hpp>
#include <com/sun/star/text/XText.hpp>
#include <com/sun/star/text/XTextContent.hpp>
#include <com/sun/star/text/XTextDocument.hpp>
#include <com/sun/star/text/XTextRange.hpp>
#include <com/sun/star/text/XTextRangeCompare.hpp>
#include <com/sun/star/text/XTextViewCursorSupplier.hpp>
#include <com/sun/star/text/XTextViewCursor.hpp>
#include <com/sun/star/text/TextContentAnchorType.hpp>
#include <com/sun/star/text/WrapTextMode.hpp>
#include <com/sun/star/document/XUndoManager.hpp>
#include <com/sun/star/document/XUndoManagerSupplier.hpp>
#include <com/sun/star/document/XDocumentProperties.hpp>
#include <com/sun/star/document/XDocumentPropertiesSupplier.hpp>
#include <com/sun/star/document/XUndoAction.hpp>
#include <com/sun/star/document/UndoFailedException.hpp>
#include <com/sun/star/lang/Locale.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/util/XModifiable.hpp>
#include <com/sun/star/util/Date.hpp>
#include <com/sun/star/util/XNumberFormats.hpp>
#include <com/sun/star/util/XNumberFormatsSupplier.hpp>
#include <com/sun/star/util/XProtectable.hpp>
#include <com/sun/star/util/XReplaceable.hpp>
#include <com/sun/star/util/XReplaceDescriptor.hpp>
#include <com/sun/star/util/XSearchable.hpp>
#include <com/sun/star/util/XSearchDescriptor.hpp>
#include <com/sun/star/view/XSelectionSupplier.hpp>
#include <com/sun/star/lang/XServiceInfo.hpp>
#include <com/sun/star/uno/Exception.hpp>
#include <com/sun/star/uno/XComponentContext.hpp>
#include <rtl/ustring.hxx>
#include <rtl/string.hxx>
#include <cppuhelper/implbase1.hxx>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <vector>

namespace pluginhost
{
// Defined in command_engine.cxx. Set for the command currently running on the main thread.
extern std::string g_sessionKey;

// Defined below; used by the executeMethod native paths that own their own Undo context.
// Returns false when no unlocked undo context could be opened; the caller must then not mutate.
bool beginUndoContext();
bool endUndoContext(bool rollback);

using css::uno::Any;
using css::uno::Reference;
using css::uno::Sequence;
using css::uno::UNO_QUERY;
using css::uno::UNO_QUERY_THROW;
using css::uno::XInterface;

namespace
{
void goLeftChecked(const Reference<css::text::XTextCursor>& cursor, sal_Int32 count, bool expand);

// Calc's GoToCell slot publishes the cursor in this frame, including the active end of a block.
// Query its immediate status only; executing the command would move the selection.
class CursorStatus final : public cppu::WeakImplHelper1<css::frame::XStatusListener>
{
public:
    rtl::OUString address;
    void SAL_CALL statusChanged(const css::frame::FeatureStateEvent& e) override
    {
        address.clear();
        if (e.FeatureURL.Complete == rtl::OUString::createFromAscii(".uno:GoToCell") && e.IsEnabled && !e.Requery)
            e.State >>= address;
    }
    void SAL_CALL disposing(const css::lang::EventObject&) override { address.clear(); }
};

css::table::CellRangeAddress rectangularCursor(const Reference<css::frame::XController>& controller,
    const Reference<css::sheet::XSpreadsheet>& sheet, const css::table::CellRangeAddress& bounds)
{
    // A session identifies a model, not an individual window on that model.
    Reference<css::frame::XModel2> model(controller->getModel(), UNO_QUERY_THROW);
    const auto views = model->getControllers();
    if (!views.is() || !views->hasMoreElements()
        || Reference<css::frame::XController>(views->nextElement(), UNO_QUERY_THROW) != controller
        || views->hasMoreElements())
        throw std::runtime_error("active cell requires an unambiguous Calc view");

    css::util::URL url;
    url.Complete = rtl::OUString::createFromAscii(".uno:GoToCell");
    if (!css::util::URLTransformer::create(HostService::instance().context())->parseStrict(url))
        throw std::runtime_error("invalid Calc cursor status URL");
    Reference<css::frame::XDispatchProvider> frame(controller->getFrame(), UNO_QUERY_THROW);
    const auto slot = frame->queryDispatch(url, rtl::OUString::createFromAscii("_self"), 0);
    if (!slot.is()) throw std::runtime_error("Calc cursor status unavailable");
    auto* status = new CursorStatus;
    Reference<css::frame::XStatusListener> listener(status);
    slot->addStatusListener(listener, url);
    slot->removeStatusListener(listener, url);
    // Accept only the observed absolute A1 form. Never resolve a name, range, or foreign sheet.
    const auto text = utf8FromOUString(status->address);
    size_t i = 1;
    if (text.empty() || text[0] != '$') throw std::runtime_error("unknown Calc cursor address");
    while (i < text.size() && text[i] >= 'A' && text[i] <= 'Z') ++i;
    if (i == 1 || i + 1 >= text.size() || text[i++] != '$' || text[i] < '1' || text[i] > '9'
        || text.find_first_not_of("0123456789", i) != std::string::npos)
        throw std::runtime_error("unknown Calc cursor address");
    Reference<css::sheet::XCellRangeAddressable> cell(sheet->getCellRangeByName(status->address), UNO_QUERY_THROW);
    const auto pos = cell->getRangeAddress();
    if (pos.Sheet != bounds.Sheet || pos.StartColumn != pos.EndColumn || pos.StartRow != pos.EndRow
        || pos.StartColumn < bounds.StartColumn || pos.StartColumn > bounds.EndColumn
        || pos.StartRow < bounds.StartRow || pos.StartRow > bounds.EndRow)
        throw std::runtime_error("Calc cursor outside selected range");
    return pos;
}

int g_commandSeq = 0;
std::string g_commandTitle;
Reference<css::document::XUndoManager> g_commandUndo;

void requireCommandUndo()
{
    if (!g_commandUndo.is() || g_commandUndo->isLocked())
        throw std::runtime_error("an unlocked command undo context is required");
}

// The session document's own metadata (dc:language). Separate from character/proofing CharLocale, which
// documentLanguage() reads from the default style; see ApiCore below.
Reference<css::document::XDocumentProperties> documentProperties(const Reference<css::frame::XModel>& model)
{
    Reference<css::document::XDocumentPropertiesSupplier> supplier(model, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("the document does not supply document properties");
    Reference<css::document::XDocumentProperties> props = supplier->getDocumentProperties();
    if (!props.is())
        throw std::runtime_error("the document has no document properties");
    return props;
}

// One command-owned undo action that rewrites the document LANGUAGE metadata. LO 25.8 writes dc:language
// but records NO undo entry for a document-property change (measured; also why the pinned plugin's Revert
// would leave fr-FR behind). Registering this action inside the running "Plugin command #N" context makes
// the single plugin Undo restore the prior Locale alongside the highlight formatting. It restores the whole
// Locale (language + country), so a setter that only changed the tag cannot leave a half-edited locale.
class LanguageUndoAction final : public cppu::WeakImplHelper1<css::document::XUndoAction>
{
public:
    LanguageUndoAction(Reference<css::frame::XModel> model, css::lang::Locale before,
                       css::lang::Locale after)
        : m_model(std::move(model)), m_before(std::move(before)), m_after(std::move(after))
    {
    }

    // XUndoAction
    void SAL_CALL undo() override { write(m_before); }
    void SAL_CALL redo() override { write(m_after); }
    rtl::OUString SAL_CALL getTitle() override
    {
        return rtl::OUString::createFromAscii("Document language");
    }

private:
    // Uses only the originating weak model so a disposed document fails loudly (UndoFailedException)
    // instead of writing into whatever document is current later.
    void write(const css::lang::Locale& value)
    {
        Reference<css::frame::XModel> model(m_model.get(), UNO_QUERY);
        if (!model.is())
            throw css::document::UndoFailedException(
                rtl::OUString::createFromAscii("the document is gone"),
                Reference<css::uno::XInterface>(), Any());
        try
        {
            documentProperties(model)->setLanguage(value);
        }
        catch (const css::uno::Exception& e)
        {
            throw css::document::UndoFailedException(e.Message, Reference<css::uno::XInterface>(),
                                                     Any(e));
        }
    }

    css::uno::WeakReference<css::frame::XModel> m_model;
    css::lang::Locale m_before;
    css::lang::Locale m_after;
};

// Parses a BCP-47 "language[-REGION]" tag into a Locale. Only the 2-3 letter language and one optional
// region subtag are accepted; a script/variant/extension subtag is refused rather than silently
// truncated (which would write the wrong dc:language). Region is upper-cased as UNO expects.
css::lang::Locale parseLanguageTag(const std::string& tag)
{
    std::vector<std::string> parts;
    std::string current;
    for (const char ch : tag)
    {
        if (ch == '-')
        {
            parts.push_back(current);
            current.clear();
        }
        else
        {
            current.push_back(ch);
        }
    }
    parts.push_back(current);
    if (parts.empty() || parts.size() > 2)
        throw std::runtime_error("language tag must be language or language-REGION");
    const std::string& lang = parts[0];
    if (lang.size() < 2 || lang.size() > 3)
        throw std::runtime_error("language subtag must be 2 or 3 letters");
    for (const char ch : lang)
    {
        if (!((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z')))
            throw std::runtime_error("language subtag must be letters");
    }
    std::string region;
    if (parts.size() == 2)
    {
        region = parts[1];
        if (region.size() != 2)
            throw std::runtime_error("region subtag must be 2 characters; script/variant is not supported");
        for (char& ch : region)
        {
            if (!((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z')))
                throw std::runtime_error("region subtag must be letters");
            if (ch >= 'a' && ch <= 'z')
                ch = static_cast<char>(ch - 'a' + 'A');
        }
    }
    return css::lang::Locale(utf8ToOUString(lang), utf8ToOUString(region), rtl::OUString());
}

std::string formatLanguageTag(const css::lang::Locale& locale)
{
    const std::string language = utf8FromOUString(locale.Language);
    const std::string country = utf8FromOUString(locale.Country);
    const std::string variant = utf8FromOUString(locale.Variant);
    if (language.empty())
        throw std::runtime_error("the document language metadata is empty");
    // Locale.idl: since LO 4.2 an unrepresentable BCP-47 tag is stored as Language=="qlt" with the
    // full tag in Variant. Returning "qlt" (or "qlt-XX") would report a language the document does
    // not have, so this representation returns the stored tag verbatim.
    if (language == "qlt")
    {
        if (variant.empty())
            throw std::runtime_error("the document language metadata is a qlt locale with no tag");
        return variant;
    }
    return country.empty() ? language : language + "-" + country;
}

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

Reference<css::table::XCellRange> rangeOf(const Reference<css::sheet::XSpreadsheet>& sheet, const std::string& addr)
{
    return Reference<css::table::XCellRange>(sheet->getCellRangeByName(utf8ToOUString(addr)), UNO_QUERY_THROW);
}

Reference<css::table::XCellRange> rangeOf(const std::string& sheetName, const std::string& addr)
{
    return rangeOf(sheetByName(sheetName), addr);
}

void requireUnprotected(const Reference<css::sheet::XSpreadsheet>& sheet)
{
    if (Reference<css::util::XProtectable>(sheet, UNO_QUERY_THROW)->isProtected())
        throw std::runtime_error("protected sheet");
}

std::string quoteJson(const std::string& s)
{
    return "\"" + jsonEscape(s) + "\"";
}

// Largest range (in cells) that Calc range operations accept. A range such as A1:XFD1048576 has 17 billion
// cells, and getDataArray on it would allocate gigabytes.
const sal_Int64 kMaxRangeCells = 1000000;

struct RangeSize
{
    sal_Int32 rows;
    sal_Int32 cols;
};

// Size of a range from its address, checked before any data is read or written.
RangeSize checkedRangeSize(const css::table::CellRangeAddress& a)
{
    const sal_Int64 rows = static_cast<sal_Int64>(a.EndRow) - a.StartRow + 1;
    const sal_Int64 cols = static_cast<sal_Int64>(a.EndColumn) - a.StartColumn + 1;
    if (rows <= 0 || cols <= 0 || rows * cols > kMaxRangeCells)
        throw std::runtime_error("range is too large: more than " + std::to_string(kMaxRangeCells) + " cells");
    RangeSize size;
    size.rows = static_cast<sal_Int32>(rows);
    size.cols = static_cast<sal_Int32>(cols);
    return size;
}

RangeSize checkedRangeSize(const Reference<css::table::XCellRange>& range)
{
    Reference<css::sheet::XCellRangeAddressable> addressable(range, UNO_QUERY_THROW);
    return checkedRangeSize(addressable->getRangeAddress());
}

std::string jsonBounds(const css::table::CellRangeAddress& address)
{
    // Normalise here so callers never depend on UNO returning a top-left-first address for a reversed range
    // such as "C3:B2". This is a pure min/max over four integers.
    const sal_Int32 startColumn = std::min(address.StartColumn, address.EndColumn);
    const sal_Int32 endColumn = std::max(address.StartColumn, address.EndColumn);
    const sal_Int32 startRow = std::min(address.StartRow, address.EndRow);
    const sal_Int32 endRow = std::max(address.StartRow, address.EndRow);
    return "[" + std::to_string(startColumn) + "," + std::to_string(startRow) + ","
        + std::to_string(endColumn) + "," + std::to_string(endRow) + "]";
}

void requireStandaloneCell(const Reference<css::sheet::XSpreadsheet>& sheet,
                           const Reference<css::table::XCellRange>& range)
{
    auto cursor = sheet->createCursorByRange(Reference<css::sheet::XSheetCellRange>(range, UNO_QUERY_THROW));
    Reference<css::sheet::XCellRangeAddressable> addressable(cursor, UNO_QUERY_THROW);
    cursor->collapseToMergedArea();
    const auto merged = addressable->getRangeAddress();
    if (merged.StartColumn != merged.EndColumn || merged.StartRow != merged.EndRow)
        throw std::runtime_error("merged cell cannot be edited");
    cursor->collapseToCurrentArray();
    Reference<css::sheet::XArrayFormulaRange> array(cursor, UNO_QUERY_THROW);
    if (!array->getArrayFormula().isEmpty())
        throw std::runtime_error("array formula cell cannot be edited");
}

void requireRangeOnSheet(const Reference<css::sheet::XSpreadsheet>& sheet,
                         const Reference<css::table::XCellRange>& range)
{
    const auto sheetAddress = Reference<css::sheet::XCellRangeAddressable>(sheet, UNO_QUERY_THROW)->getRangeAddress();
    const auto address = Reference<css::sheet::XCellRangeAddressable>(range, UNO_QUERY_THROW)->getRangeAddress();
    if (address.Sheet != sheetAddress.Sheet)
        throw std::runtime_error("invalid cell range for sheet");
}

void requireEditableCell(const Reference<css::sheet::XSpreadsheet>& sheet,
                         const Reference<css::table::XCellRange>& range)
{
    requireCommandUndo();
    requireUnprotected(sheet);
    requireRangeOnSheet(sheet, range);
    requireStandaloneCell(sheet, range);
}

std::optional<css::table::CellRangeAddress> selectionAddress(const Any& selection)
{
    const Reference<css::sheet::XCellRangeAddressable> addressable(selection, UNO_QUERY);
    if (!addressable.is() || !Reference<css::table::XCellRange>(selection, UNO_QUERY).is()
        || Reference<css::sheet::XSheetCellRanges>(selection, UNO_QUERY).is())
        return std::nullopt;
    return addressable->getRangeAddress();
}

// Splits pasted plain text into a cell block: rows on a line break, columns on a tab.
// A trailing line break terminates the last row instead of starting an empty one, which is how
// the ONLYOFFICE spreadsheet clipboard parser treats it. Commas and quotes are ordinary
// characters: a paste is literal text, not CSV.
std::vector<std::vector<std::string>> splitPasteText(const std::string& text)
{
    std::vector<std::vector<std::string>> rows;
    std::vector<std::string> row;
    std::string cell;
    for (std::size_t i = 0; i < text.size(); ++i)
    {
        const char c = text[i];
        if (c == '\r')
        {
            // CRLF and a bare CR are both one line break.
            if (i + 1 < text.size() && text[i + 1] == '\n')
                ++i;
            row.push_back(cell);
            cell.clear();
            rows.push_back(row);
            row.clear();
            continue;
        }
        if (c == '\n')
        {
            row.push_back(cell);
            cell.clear();
            rows.push_back(row);
            row.clear();
            continue;
        }
        if (c == '\t')
        {
            row.push_back(cell);
            cell.clear();
            continue;
        }
        cell += c;
    }
    if (!cell.empty() || !row.empty())
    {
        row.push_back(cell);
        rows.push_back(row);
    }
    return rows;
}

// The seven Excel date codes the pinned Date Picker emits (datepicker/scripts), plus the ONE plain-text
// code `fixer` applies before writing a currency rate. Calc stores date tokens uppercase in the en-US
// number format table, but "@" (text) is stored verbatim, so it is returned as-is (MLR-32, MLR-60).
rtl::OUString calcNumberFormatCode(const std::string& code)
{
    const auto format = utf8ToOUString(code).toAsciiUpperCase();
    if (format == "@")
        return utf8ToOUString("@");
    if (format != "MM/DD/YYYY" && format != "DDDD, MMMM DD, YYYY" && format != "MMMM DD, YYYY"
        && format != "MM/DD/YY" && format != "YYYY-MM-DD" && format != "DD-MMM-YY"
        && format != "MM.DD.YYYY")
        throw std::runtime_error("unsupported number format code");
    return format;
}

std::string jsonFromAny(const Any& a)
{
    double d = 0.0;
    if (a >>= d)
        return formatJsonNumber(d); // locale independent; NaN and infinity become null
    rtl::OUString ou;
    if (a >>= ou)
        return quoteJson(utf8FromOUString(ou));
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

// Applies the character properties the shim sends onto one covered text range. Unknown keys are
// refused so a shim bug cannot silently drop formatting. Colours arrive as [r, g, b] integers 0..255
// (ONLYOFFICE SetColor) and become the 0xRRGGBB sal_Int32 that Writer's CharColor expects.
constexpr double kHundredthMillimetersPerTwip = 2540.0 / 1440.0;

void applyTextPropertySet(const Reference<css::beans::XPropertySet>& set, const JsonValue& props);
void applyParagraphProperties(const Reference<css::beans::XPropertySet>& set, const JsonValue& props);
std::string getTextPrJsonFromSet(const Reference<css::beans::XPropertySet>& set,
                                 const Reference<css::beans::XPropertyState>& state);

void applyTextProperties(const Reference<css::text::XTextRange>& range, const JsonValue& props)
{
    Reference<css::beans::XPropertySet> set(range, UNO_QUERY);
    if (!set.is())
        throw std::runtime_error("the text range does not support character properties");
    applyTextPropertySet(set, props);
}

// The character-property body is shared with ApiStyle: a Writer style object exposes the same
// Char* properties as a text range, so ApiStyle.SetTextPr reuses this one owner instead of a copy.
void applyTextPropertySet(const Reference<css::beans::XPropertySet>& set, const JsonValue& props)
{
    if (!props.isObject())
        throw std::runtime_error("text properties must be an object");
    for (const auto& entry : props.object)
    {
        const std::string& key = entry.first;
        const JsonValue& value = entry.second;
        if (key == "bold")
        {
            if (value.kind != JsonValue::Kind::Bool)
                throw std::runtime_error("bold must be a boolean");
            set->setPropertyValue(utf8ToOUString("CharWeight"),
                                  Any(static_cast<float>(value.boolean ? 150.0 : 100.0)));
        }
        else if (key == "italic")
        {
            if (value.kind != JsonValue::Kind::Bool)
                throw std::runtime_error("italic must be a boolean");
            set->setPropertyValue(utf8ToOUString("CharPosture"),
                                  Any(value.boolean ? css::awt::FontSlant_ITALIC
                                                    : css::awt::FontSlant_NONE));
        }
        else if (key == "fontSize")
        {
            if (value.kind != JsonValue::Kind::Number || !(value.number > 0.0))
                throw std::runtime_error("fontSize must be a positive number");
            set->setPropertyValue(utf8ToOUString("CharHeight"), Any(static_cast<float>(value.number)));
        }
        else if (key == "fontFamily")
        {
            if (value.kind != JsonValue::Kind::String || value.str.empty())
                throw std::runtime_error("fontFamily must be a nonempty string");
            set->setPropertyValue(utf8ToOUString("CharFontName"), Any(utf8ToOUString(value.str)));
        }
        else if (key == "color")
        {
            // ONLYOFFICE SetColor(null) / SetColor(r,g,b,true) removes the explicit colour, leaving
            // the run inheriting its style. Writer's "no colour" sentinel is COL_TRANSPARENT (-1),
            // which is exactly what the read side reports back as null.
            if (value.kind == JsonValue::Kind::Null)
            {
                // -1 is Writer's COL_TRANSPARENT sentinel ("no explicit colour"); the read side
                // below maps any negative back to null.
                set->setPropertyValue(utf8ToOUString("CharColor"), Any(static_cast<sal_Int32>(-1)));
                continue;
            }
            if (value.kind != JsonValue::Kind::Array || value.array.size() != 3)
                throw std::runtime_error("color must be [r, g, b] or null");
            sal_Int32 rgb = 0;
            for (const JsonValue& component : value.array)
            {
                if (component.kind != JsonValue::Kind::Number || !(component.number >= 0.0)
                    || !(component.number <= 255.0))
                    throw std::runtime_error("color components must be numbers 0..255");
                rgb = (rgb << 8) | (static_cast<sal_Int32>(component.number) & 0xFF);
            }
            set->setPropertyValue(utf8ToOUString("CharColor"), Any(rgb));
        }
        else if (key == "underline")
        {
            if (value.kind != JsonValue::Kind::Bool)
                throw std::runtime_error("underline must be a boolean");
            set->setPropertyValue(utf8ToOUString("CharUnderline"),
                                  Any(static_cast<sal_Int16>(value.boolean
                                                                 ? css::awt::FontUnderline::SINGLE
                                                                 : css::awt::FontUnderline::NONE)));
        }
        else if (key == "strikeout")
        {
            if (value.kind != JsonValue::Kind::Bool)
                throw std::runtime_error("strikeout must be a boolean");
            set->setPropertyValue(utf8ToOUString("CharStrikeout"),
                                  Any(static_cast<sal_Int16>(value.boolean
                                                                 ? css::awt::FontStrikeout::SINGLE
                                                                 : css::awt::FontStrikeout::NONE)));
        }
        else if (key == "doubleStrikeout")
        {
            if (value.kind != JsonValue::Kind::Bool)
                throw std::runtime_error("doubleStrikeout must be a boolean");
            set->setPropertyValue(utf8ToOUString("CharStrikeout"),
                                  Any(static_cast<sal_Int16>(value.boolean
                                                                 ? css::awt::FontStrikeout::DOUBLE
                                                                 : css::awt::FontStrikeout::NONE)));
        }
        else if (key == "caps")
        {
            if (value.kind != JsonValue::Kind::Bool)
                throw std::runtime_error("caps must be a boolean");
            set->setPropertyValue(utf8ToOUString("CharCaseMap"),
                                  Any(static_cast<sal_Int16>(value.boolean
                                                                 ? css::style::CaseMap::UPPERCASE
                                                                 : css::style::CaseMap::NONE)));
        }
        else if (key == "smallCaps")
        {
            if (value.kind != JsonValue::Kind::Bool)
                throw std::runtime_error("smallCaps must be a boolean");
            set->setPropertyValue(utf8ToOUString("CharCaseMap"),
                                  Any(static_cast<sal_Int16>(value.boolean
                                                                 ? css::style::CaseMap::SMALLCAPS
                                                                 : css::style::CaseMap::NONE)));
        }
        else if (key == "spacing")
        {
            // ONLYOFFICE SetSpacing takes TWIPS (or null to clear); Writer's CharKerning is 1/100 mm.
            if (value.kind == JsonValue::Kind::Null)
            {
                set->setPropertyValue(utf8ToOUString("CharKerning"), Any(static_cast<sal_Int16>(0)));
            }
            else if (value.kind == JsonValue::Kind::Number)
            {
                const double kerning = std::round(value.number * kHundredthMillimetersPerTwip);
                if (!std::isfinite(kerning)
                    || kerning < std::numeric_limits<sal_Int16>::min()
                    || kerning > std::numeric_limits<sal_Int16>::max())
                    throw std::runtime_error("spacing must be a representable number of twips");
                set->setPropertyValue(utf8ToOUString("CharKerning"),
                                      Any(static_cast<sal_Int16>(kerning)));
            }
            else
            {
                throw std::runtime_error("spacing must be a number of twips or null");
            }
        }
        else if (key == "highlight")
        {
            // ONLYOFFICE ApiTextPr.SetHighlight(name) (word/apiBuilder.js:17866) -> Writer's CharHighlight
            // (CharacterProperties.idl:442, [optional] util::Color = sal_Int32). This is a SEPARATE
            // property from CharColor (foreground) and CharBackColor (shading), so writing it never disturbs
            // those. The shim packs the named colour to 0xRRGGBB, or -1 for the literal "none".
            if (value.kind != JsonValue::Kind::Number)
                throw std::runtime_error("highlight must be a 0xRRGGBB integer or -1");
            const double raw = value.number;
            if (!std::isfinite(raw) || std::floor(raw) != raw || raw < -1.0
                || raw > static_cast<double>(0xFFFFFF))
                throw std::runtime_error("highlight must be an integer in -1..0xFFFFFF");
            set->setPropertyValue(utf8ToOUString("CharHighlight"),
                                  Any(static_cast<sal_Int32>(raw)));
        }
        else
        {
            throw std::runtime_error("unknown text property: " + key);
        }
    }
}

// Reads one character property from ``range`` and serialises it for the shim. AMBIGUOUS_VALUE
// (a mixed-format selection) reads as JSON null: the shim maps that to upstream's `undefined`,
// which is exactly how sdkjs reports mixed properties (Editor/Styles.js Compare). Every other
// state reads the concrete value. Colour comes back as [r, g, b] (ONLYOFFICE GetColor), font
// size as POINTS (CharHeight), matching the host's existing setter direction.
std::string readTextProperty(const Reference<css::beans::XPropertySet>& set,
                             const Reference<css::beans::XPropertyState>& state,
                             const char* property, const std::string& jsonKey)
{
    if (state.is() && state->getPropertyState(utf8ToOUString(property))
                      == css::beans::PropertyState_AMBIGUOUS_VALUE)
        return "\"" + jsonKey + "\":null";
    const Any value = set->getPropertyValue(utf8ToOUString(property));
    if (jsonKey == "bold")
    {
        float weight = 100.0f;
        value >>= weight;
        return "\"" + jsonKey + "\":" + (weight >= 150.0f ? "true" : "false");
    }
    if (jsonKey == "italic")
    {
        css::awt::FontSlant posture = css::awt::FontSlant_NONE;
        value >>= posture;
        return "\"" + jsonKey + "\":" + (posture == css::awt::FontSlant_ITALIC ? "true" : "false");
    }
    if (jsonKey == "fontSize")
    {
        float height = 0.0f;
        value >>= height;
        return "\"" + jsonKey + "\":" + std::to_string(height);
    }
    if (jsonKey == "fontFamily")
    {
        rtl::OUString family;
        if (value >>= family)
            return "\"" + jsonKey + "\":\"" + jsonEscape(utf8FromOUString(family)) + "\"";
        return "\"" + jsonKey + "\":null";
    }
    if (jsonKey == "underline")
    {
        sal_Int16 underline = 0;
        value >>= underline;
        return "\"" + jsonKey + "\":" + (underline == css::awt::FontUnderline::SINGLE
                                             ? "true" : "false");
    }
    if (jsonKey == "color")
    {
        sal_Int32 rgb = 0;
        value >>= rgb;
        // Writer's unset/auto colour is -1 (COL_TRANSPARENT, measured on 25.8.7.3); that is not
        // a colour, so it reads as null like an ONLYOFFICE property that was never set.
        if (rgb < 0)
            return "\"" + jsonKey + "\":null";
        return "\"" + jsonKey + "\":[" + std::to_string((rgb >> 16) & 0xFF) + ","
               + std::to_string((rgb >> 8) & 0xFF) + "," + std::to_string(rgb & 0xFF) + "]";
    }
    if (jsonKey == "strikeout")
    {
        sal_Int16 strikeout = 0;
        value >>= strikeout;
        // SINGLE only; a DOUBLE strikeout is reported by its own getter, not as a single strikeout.
        return "\"" + jsonKey + "\":" + (strikeout == css::awt::FontStrikeout::SINGLE
                                             ? "true" : "false");
    }
    if (jsonKey == "doubleStrikeout")
    {
        sal_Int16 strikeout = 0;
        value >>= strikeout;
        return "\"" + jsonKey + "\":" + (strikeout == css::awt::FontStrikeout::DOUBLE
                                             ? "true" : "false");
    }
    if (jsonKey == "caps")
    {
        sal_Int16 caseMap = 0;
        value >>= caseMap;
        return "\"" + jsonKey + "\":" + (caseMap == css::style::CaseMap::UPPERCASE
                                             ? "true" : "false");
    }
    if (jsonKey == "smallCaps")
    {
        sal_Int16 caseMap = 0;
        value >>= caseMap;
        return "\"" + jsonKey + "\":" + (caseMap == css::style::CaseMap::SMALLCAPS
                                             ? "true" : "false");
    }
    if (jsonKey == "spacing")
    {
        sal_Int16 kerning = 0;
        value >>= kerning;
        return "\"" + jsonKey + "\":" + std::to_string(
            std::lround(kerning / kHundredthMillimetersPerTwip));
    }
    throw std::runtime_error("unknown text property: " + jsonKey);
}

// The live Writer selection as a model cursor, cloned from the view cursor so formatting it does
// not move the visible selection. Unlike insertRunsAtCaret this keeps the selected span (no
// collapseToEnd): SetTextPr formats the EXISTING text in place and must not replace it.
Reference<css::text::XTextRange> writerSelection(const std::string& sessionKey)
{
    Reference<css::frame::XModel> model = sessionModel();
    if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
        throw std::runtime_error("the Writer selection is not available in Calc");
    Reference<css::frame::XController> controller = model->getCurrentController();
    if (!controller.is())
        throw std::runtime_error("the document has no controller");
    Reference<css::text::XTextViewCursorSupplier> supplier(controller, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("the controller has no text view cursor (not a text document)");
    Reference<css::text::XTextViewCursor> view = supplier->getViewCursor();
    Reference<css::text::XTextRange> caret(view, UNO_QUERY);
    if (!caret.is())
        throw std::runtime_error("view cursor is not a text range");
    Reference<css::text::XText> body = view->getText();
    Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(caret);
    if (!cursor.is())
        throw std::runtime_error("cannot clone the selection");
    return Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW);
}

// Decodes the payload of a base64 data: URL into bytes. ONLYOFFICE's Api.CreateImage takes a data:
// URL or an http(s) URL; measured on 25.8.7.3, GraphicProvider does NOT decode a data: URL (it
// answers an empty graphic with no error), so the bytes are decoded here and handed over as a
// memory stream instead. Whitespace is tolerated; '=' padding is stripped before decoding.
bool decodeDataUrl(const std::string& url, Sequence<sal_Int8>& out)
{
    static const std::string prefix = "data:";
    if (url.compare(0, prefix.size(), prefix) != 0)
        return false;
    const std::size_t marker = url.find(";base64,");
    if (marker == std::string::npos)
        return false;
    const std::size_t start = marker + std::strlen(";base64,");
    auto value = [](char c) -> int
    {
        if (c >= 'A' && c <= 'Z')
            return c - 'A';
        if (c >= 'a' && c <= 'z')
            return c - 'a' + 26;
        if (c >= '0' && c <= '9')
            return c - '0' + 52;
        if (c == '+' || c == '-')
            return 62;
        if (c == '/' || c == '_')
            return 63;
        return -1;
    };
    std::vector<sal_Int8> bytes;
    bytes.reserve((url.size() - start) / 4 * 3 + 3);
    unsigned accumulator = 0;
    int bits = 0;
    for (std::size_t i = start; i < url.size(); ++i)
    {
        const char c = url[i];
        if (c == '=')
            break;
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n')
            continue;
        const int v = value(c);
        if (v < 0)
            return false;
        accumulator = (accumulator << 6) | static_cast<unsigned>(v);
        bits += 6;
        if (bits >= 8)
        {
            bits -= 8;
            bytes.push_back(static_cast<sal_Int8>((accumulator >> bits) & 0xFF));
        }
    }
    if (bytes.empty())
        return false;
    out = Sequence<sal_Int8>(static_cast<sal_Int32>(bytes.size()));
    if (!bytes.empty())
        std::memcpy(out.getArray(), bytes.data(), bytes.size());
    return true;
}

// ONE image at an already-positioned model cursor, from a data: URL and an EMU size. Measured on
// 25.8.7.3 on an UNSAVED, URL-less document: the graphic must come from an InputStream (a data: URL
// through GraphicURL/GraphicProvider yields a placeholder), the size properties are Width/Height in
// 1/100 mm (GraphicWidth is an Unknown property), and setting the size BEFORE the insert keeps this a
// single Undo ("Insert Drawing object"). Setting Width after the insert produces a second Undo
// "Change style: ImageN", so the order in this function is load-bearing.
//
// `wrapping` selects the anchor: "inline" (the default when the plugin never called
// SetWrappingStyle) inserts an AS_CHARACTER frame that occupies a cursor step but no text; "inFront"
// inserts an anchored, text-ignoring frame that overlaps the text. Only these two are accepted here;
// the caller validates the string first.
void insertImageAt(Reference<css::text::XText> body, Reference<css::text::XTextCursor> cursor,
                   const std::string& src, double widthEmu, double heightEmu,
                   const std::string& wrapping)
{
    if (!std::isfinite(widthEmu) || !std::isfinite(heightEmu) || widthEmu <= 0 || heightEmu <= 0)
        throw std::runtime_error("image width and height must be positive EMU sizes");
    Sequence<sal_Int8> bytes;
    if (!decodeDataUrl(src, bytes))
        throw std::runtime_error("image source must be a data: URL with a base64 payload");
    // Two different factories, both measured on 25.8.7.3: GraphicProvider and the SequenceInputStream
    // come from the COMPONENT CONTEXT's service manager (the document factory answers "unknown service:
    // com.sun.star.graphic.GraphicProvider"), while TextGraphicObject comes from the DOCUMENT's factory
    // (the context service manager returns an empty reference for it). insertHtmlAtCaret already uses
    // the context for its stream.
    const Reference<css::uno::XComponentContext> context = HostService::instance().context();
    if (!context.is())
        throw std::runtime_error("no component context for image services");
    const Reference<css::lang::XMultiComponentFactory> services = context->getServiceManager();
    if (!services.is())
        throw std::runtime_error("no service manager for image services");
    const Reference<css::uno::XInterface> created = services->createInstanceWithContext(
        utf8ToOUString("com.sun.star.graphic.GraphicProvider"), context);
    Reference<css::graphic::XGraphicProvider> provider(created, UNO_QUERY);
    if (!provider.is())
        throw std::runtime_error("cannot create the graphic provider");
    const Reference<css::io::XSeekableInputStream> stream
        = css::io::SequenceInputStream::createStreamFromSequence(context, bytes);
    if (!stream.is())
        throw std::runtime_error("cannot create the image input stream");
    css::uno::Sequence<css::beans::PropertyValue> media(1);
    media[0].Name = "InputStream";
    media[0].Value <<= stream;
    const Reference<css::graphic::XGraphic> graphic = provider->queryGraphic(media);
    if (!graphic.is())
        throw std::runtime_error("the host could not decode the image bytes");
    // Refuse a non-Writer session before building the object (Calc has no inline text frame here).
    Reference<css::frame::XModel> model = sessionModel();
    if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
        throw std::runtime_error("inline images are Writer-only");
    Reference<css::lang::XMultiServiceFactory> factory(model, UNO_QUERY_THROW);
    const Reference<css::uno::XInterface> obj = factory->createInstance(utf8ToOUString(
        "com.sun.star.text.TextGraphicObject"));
    Reference<css::beans::XPropertySet> properties(obj, UNO_QUERY);
    if (!properties.is())
        throw std::runtime_error("cannot create a text graphic object");
    // EMU -> 1/100 mm: ONLYOFFICE converts EMU to mm as EMU/36000 (word/apiBuilder.js
    // private_EMU2MM), so 1/100 mm is EMU/360. Width and Height are 1/100 mm on this object.
    const bool inFront = wrapping == "inFront";
    // MEASURED ORACLE, 25.8.7.3: the properties below are what Writer's own DOCX importer produces
    // for a Word drawing with <wp:wrapNone/> and behindDoc="0" (i.e. "In Front of Text"), read back
    // through UNO from a synthetic docx. It is NOT AT_PARAGRAPH and NOT WrapTextMode_NONE: the
    // importer maps wrapNone to WrapTextMode_THROUGH (text flow ignores the object) and anchors the
    // graphic AT_CHARACTER. `wp:inline` by contrast reads AS_CHARACTER + DYNAMIC. Both carry
    // Opaque=true and SurroundContour=false. So inFront copies the importer's foreground triple
    // (AT_CHARACTER, THROUGH, Opaque) instead of guessing from ONLYOFFICE's NONE/behindDoc naming.
    properties->setPropertyValue(
        utf8ToOUString("AnchorType"),
        Any(inFront ? css::text::TextContentAnchorType_AT_CHARACTER
                    : css::text::TextContentAnchorType_AS_CHARACTER));
    if (inFront)
    {
        properties->setPropertyValue(utf8ToOUString("Surround"),
                                     Any(css::text::WrapTextMode_THROUGH));
        properties->setPropertyValue(utf8ToOUString("SurroundContour"), Any(false));
        properties->setPropertyValue(utf8ToOUString("Opaque"), Any(true));
    }
    properties->setPropertyValue(utf8ToOUString("Graphic"), Any(graphic));
    properties->setPropertyValue(utf8ToOUString("Width"),
                                 Any(static_cast<sal_Int32>(std::lround(widthEmu / 360.0))));
    properties->setPropertyValue(utf8ToOUString("Height"),
                                 Any(static_cast<sal_Int32>(std::lround(heightEmu / 360.0))));
    Reference<css::text::XTextContent> content(obj, UNO_QUERY);
    if (!content.is())
        throw std::runtime_error("the created object is not text content");
    body->insertTextContent(Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW), content, false);
}

// Inserts a run block at an already-positioned model cursor. A segment is either a text string or one
// Writer control character (TAB / soft LINE_BREAK). It must be two passes: Writer applies
// character properties on an empty/at-cursor range to the text typed *after* it, so formatting during
// the insertion loop leaks onto the following segment (measured: "RAN" stayed plain while "TAIL"
// inherited bold/italic/20pt). Pass 1 inserts all text; pass 2 walks back to the start of the inserted
// block and formats each run's exact character range. The caller supplies one Undo context
// (CommandEngine::run), so one Undo removes the block. `cursor` is consumed (its position is moved).
void insertSegmentsAt(Reference<css::text::XText> body, Reference<css::text::XTextCursor> cursor,
                      const JsonValue& segments)
{
    if (!segments.isArray() || segments.array.empty())
        throw std::runtime_error("insertRuns expects a nonempty array of segments");
    // PREFLIGHT before any document write. The insertion loop below clears a live selection and inserts
    // earlier segments before it reaches a later malformed one; a throw there leaves those edits in place
    // when the caller catches (the command-level rollback does not cover a plugin that catches per call).
    // Measured order in the loop: setString("") -> text inserts -> image validation. So every segment is
    // validated up front and only then is anything written.
    //
    // `steps` is the number of CURSOR POSITIONS each segment consumes (pass 2 walks over them). It is not
    // the string length: an inline frame adds no characters but one position, an anchored frame adds
    // neither, and a supplementary character is two UTF-16 units but one position.
    std::vector<sal_Int32> steps;
    std::vector<bool> controls;
    steps.reserve(segments.array.size());
    controls.reserve(segments.array.size());
    for (const JsonValue& segment : segments.array)
    {
        if (!segment.isObject())
            throw std::runtime_error("each run segment must be an object");
        const JsonValue* tab = segment.get("tab");
        const JsonValue* lineBreak = segment.get("lineBreak");
        const JsonValue* text = segment.get("text");
        const JsonValue* image = segment.get("image");
        const bool isTab = tab && tab->kind == JsonValue::Kind::Bool && tab->boolean;
        const bool isLineBreak = lineBreak && lineBreak->kind == JsonValue::Kind::Bool && lineBreak->boolean;
        const bool hasText = text && text->isString();
        const bool isImage = image && image->isObject();
        if ((isTab ? 1 : 0) + (isLineBreak ? 1 : 0) + (hasText ? 1 : 0) + (isImage ? 1 : 0) != 1)
            throw std::runtime_error("each run segment needs exactly one of text, tab, lineBreak or image");
        if (hasText)
        {
            steps.push_back(scalarLength(utf8ToOUString(text->str)));
        }
        else if (isImage)
        {
            const JsonValue* width = image->get("widthEmu");
            const JsonValue* height = image->get("heightEmu");
            const JsonValue* src = image->get("src");
            const JsonValue* wrapping = image->get("wrapping");
            if (!width || !height || !src || width->kind != JsonValue::Kind::Number
                || height->kind != JsonValue::Kind::Number || !src->isString())
                throw std::runtime_error("an image segment needs src, widthEmu and heightEmu");
            // Absent means "the plugin never chose a wrapping style" (the pre-slice contract): inline.
            std::string wrappingMode = "inline";
            if (wrapping)
            {
                if (!wrapping->isString())
                    throw std::runtime_error("an image wrapping must be a string");
                if (wrapping->str != "inline" && wrapping->str != "inFront")
                    throw std::runtime_error("unsupported image wrapping style: " + wrapping->str);
                wrappingMode = wrapping->str;
            }
            // MEASURED ON 25.8.7.3: an image occupies ZERO string characters in BOTH modes (getString() is
            // unchanged) and its cursor cost DIFFERS: inline (AS_CHARACTER) = 1 position (goLeft(1) from
            // after it lands before it); inFront (AT_CHARACTER, THROUGH) = 0 (text inserted on the same
            // cursor lands immediately AFTER the frame). Modelling an anchored frame as 1 step shifted
            // pass 2 by one character and formatted the wrong text (measured: marked "A" instead of "B").
            steps.push_back(wrappingMode == "inFront" ? 0 : 1);
        }
        else if (isTab)
        {
            steps.push_back(1); // a literal tab is one text position
        }
        else
        {
            steps.push_back(1); // a soft LINE_BREAK is one text position
        }
        controls.push_back(!hasText);
    }

    // If the caret carries a live selection, replace it first. Measured on 25.8.7.3: insertString with
    // replace=false does NOT delete a non-collapsed cursor selection, and the reused cursor's anchor moves
    // after each insert, so a multi-segment block over a live selection would interleave the selected text
    // between segments (e.g. "ALAA\tBBCCPH\nA" instead of "ALAA\tBB\nCCA"). Collapsing the selection to the
    // insertion point once, up front, makes every later insert land in order. setString("") is one range
    // write, so it joins the caller's single Undo context; a collapsed caret is unaffected.
    if (!cursor->getString().isEmpty())
        cursor->setString("");
    // Pass 1: insert every segment in order, remembering its character length. Measured on both
    // prebuilt releases: a tab and ControlCharacter::LINE_BREAK each occupy one text position
    // (getString() is "A\tB\nC" and goRight advances over each), unlike PARAGRAPH_BREAK.
    for (size_t index = 0; index < segments.array.size(); ++index)
    {
        const JsonValue& segment = segments.array[index];
        const JsonValue* tab = segment.get("tab");
        const JsonValue* lineBreak = segment.get("lineBreak");
        const JsonValue* text = segment.get("text");
        const JsonValue* image = segment.get("image");
        const bool isTab = tab && tab->kind == JsonValue::Kind::Bool && tab->boolean;
        const bool isLineBreak = lineBreak && lineBreak->kind == JsonValue::Kind::Bool && lineBreak->boolean;
        const bool hasText = text && text->isString();
        const bool isImage = image && image->isObject();
        Reference<css::text::XTextRange> range(cursor, UNO_QUERY_THROW);
        if (hasText)
        {
            body->insertString(range, utf8ToOUString(text->str), false);
        }
        else if (isImage)
        {
            const JsonValue* wrapping = image->get("wrapping");
            std::string wrappingMode = "inline";
            if (wrapping)
                wrappingMode = wrapping->str;
            insertImageAt(body, cursor, image->get("src")->str, image->get("widthEmu")->number,
                          image->get("heightEmu")->number, wrappingMode);
        }
        else if (isTab)
        {
            // ControlCharacter has no TAB constant in the prebuilt SDK; a literal tab is the same
            // Writer character and measures as one text position.
            body->insertString(range, utf8ToOUString("\t"), false);
        }
        else
        {
            body->insertControlCharacter(range, css::text::ControlCharacter::LINE_BREAK, false);
        }
    }

    // Pass 2: from the end of the block, step back over the total cursor cost, then select and format
    // exactly each run's own range so no property can spill onto a later segment. Both movements are
    // chunked (sal_Int16) and a false answer is a hard failure, like every other cursor walk here.
    sal_Int32 total = 0;
    for (const sal_Int32 len : steps)
        total += len;
    cursor->collapseToEnd();
    if (total > 0)
        goLeftChecked(cursor, total, false);
    for (size_t i = 0; i < segments.array.size(); ++i)
    {
        const JsonValue& segment = segments.array[i];
        const JsonValue* props = segment.get("props");
        const bool format = !controls[i] && props && props->isObject() && !props->object.empty();
        const JsonValue* image = segment.get("image");
        const bool isImage = image && image->isObject();
        // Always advance over this segment's text so the next selection starts at the right place;
        // only formatted segments keep the selection long enough to receive the properties.
        goRightChecked(cursor, steps[i], true);
        // An inline image's one cursor unit selects the image itself (getString() is still empty),
        // so formatting it would set properties on the frame; an anchored image takes zero steps and
        // is skipped without moving the cursor. Images carry no character properties.
        if (format && !isImage)
            applyTextProperties(Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW), *props);
        cursor->collapseToEnd();
    }
}

// Writer text search (ApiDocument.Search / ApiParagraph.Search), MLR-66. ONLYOFFICE returns ApiRange
// objects for each hit, so the shim keeps the hits of a search and addresses them by INTEGER ID in later
// calls of the SAME command (e.g. range.SetColor per hit).
//
// PERFORMANCE: each search enumerates the document ONCE and appends its hits to one command-owned vector;
// addressing a hit is a vector lookup. Colouring K hits therefore costs ONE document search and K cheap
// range writes, not K+1 full enumerations (re-searching per hit is O(K*N) over the whole document).
//
// IDENTITY: hit ids are NONRECYCLING (they are positions in the append-only vector), so a saved
// ApiSearchRange can never alias a different word after a later search in the same command. The vector is
// dropped at the start of every command, and hits carry the command generation they were found in, so a
// handle saved from a *previous* command fails loudly instead of formatting whatever now sits at that id.
// The registry is also session-scoped: nativeCall sets g_sessionKey and every lookup re-checks it.
//
// SCOPE: body text only. LO's own search also walks headers, footers, footnotes and frames (FindAny falls
// back to InOther), which would let a body-scoped plugin colour text it never selected, so a hit is kept
// only when its owning XText is the body text. Table cells have their own XText and are likewise excluded.
//
// The snapshotted XTextRange references stay live while the command runs. The hit list is bounded: a
// pathological search must not exhaust memory in the command thread, and an overflow is a hard error
// (never a silent partial result). 10k hits is far beyond what any pinned plugin colours at once.
constexpr std::size_t kMaxSearchHits = 10000;

struct SearchHit
{
    Reference<css::text::XTextRange> range;
    int generation;
};
std::vector<SearchHit> g_searchHits;
std::string g_searchSession;
// Incremented once per command (beginUndoContext); a saved hit id from an older generation is rejected.
int g_searchGeneration = 0;

// Per-hit id validation shared by every search-hit op: a real integer (no 1.5, no NaN/infinity) in
// [0, hits.size()) belonging to the running command. Truncating a fractional id would format the wrong
// hit; a generation mismatch means the handle was saved from an earlier command and must not resolve.
size_t searchHitIndex(double index, double generation)
{
    if (!std::isfinite(index) || index < 0.0 || index != std::floor(index))
        throw std::runtime_error("search hit id must be a non-negative integer");
    if (!std::isfinite(generation) || generation != std::floor(generation)
        || generation != static_cast<double>(g_searchGeneration))
        throw std::runtime_error("search hit handle belongs to a previous command");
    if (g_searchSession != g_sessionKey)
        throw std::runtime_error("no search is active in this command");
    if (index >= static_cast<double>(g_searchHits.size()))
        throw std::runtime_error("search hit id out of range");
    return static_cast<size_t>(index);
}

// Appends the body-only hits of one literal search to the command-owned vector and returns their ids'
// starting position. Throws (rather than truncating) when the command's hit budget would be exceeded.
std::size_t findTextHits(const std::string& text, bool caseSensitive, std::size_t& first)
{
    Reference<css::text::XTextDocument> doc(sessionModel(), UNO_QUERY_THROW);
    Reference<css::util::XSearchable> searchable(doc, UNO_QUERY);
    if (!searchable.is())
        throw std::runtime_error("the document is not searchable");
    const Reference<css::text::XText> body = doc->getText();
    Reference<css::util::XSearchDescriptor> descriptor = searchable->createSearchDescriptor();
    descriptor->setSearchString(utf8ToOUString(text));
    // Literal text, not a regular expression (a hit containing '.', '*', etc. must match literally).
    descriptor->setPropertyValue(utf8ToOUString("SearchRegularExpression"), Any(false));
    descriptor->setPropertyValue(utf8ToOUString("SearchCaseSensitive"), Any(caseSensitive));

    // findFirst/findNext are declared to return XInterface, so each reference needs an explicit
    // UNO_QUERY to XTextRange before it can be formatted or stepped past.
    if (g_searchSession != g_sessionKey)
    {
        g_searchHits.clear();
        g_searchSession = g_sessionKey;
    }
    first = g_searchHits.size();
    Reference<css::text::XTextRange> range(searchable->findFirst(descriptor), UNO_QUERY);
    while (range.is())
    {
        // Body only: LO's search continues into headers/footers/notes/frames after the body, and a hit
        // owned by another XText would be coloured outside the claimed scope.
        if (range->getText() == body)
        {
            if (g_searchHits.size() == kMaxSearchHits)
                throw std::runtime_error("search exceeds the hit limit");
            g_searchHits.push_back(SearchHit{range, g_searchGeneration});
        }
        range = Reference<css::text::XTextRange>(searchable->findNext(range->getEnd(), descriptor), UNO_QUERY);
    }
    return g_searchHits.size() - first;
}

// Handle registry for ApiTextForm (MLR-67). InsertTextForm stores the created content control here and
// hands its JS object an integer id + the command generation; every later Set/GetFormKey, Set/GetPlaceholder
// resolves the control through this registry (the shim keeps no strong UNO reference, exactly like the
// search-hit vector MLR-66). A handle saved from an earlier command is refused because its generation no
// longer matches. The placeholder text is the control's own visible text, so there is no separate store.
struct TextFormHandle
{
    Reference<css::beans::XPropertySet> props; // com.sun.star.text.ContentControl
    int generation;
};
std::vector<TextFormHandle> g_textForms;

// Validates an (id, generation) pair for a text-form op against the current command.
size_t textFormIndex(double id, double generation)
{
    if (!std::isfinite(id) || id < 0.0 || id != std::floor(id))
        throw std::runtime_error("text form id must be a non-negative integer");
    if (!std::isfinite(generation) || generation != std::floor(generation)
        || generation != static_cast<double>(g_searchGeneration))
        throw std::runtime_error("text form handle belongs to a previous command");
    if (id >= static_cast<double>(g_textForms.size()))
        throw std::runtime_error("text form id out of range");
    return static_cast<size_t>(id);
}

// Inserts runs at the caret as ONE command (ApiDocument.InsertContent). Clones the view cursor so moving
// Inserts runs at the caret as ONE command (ApiDocument.InsertContent). Clones the view cursor so moving
// the clone does not hijack the visible selection.
//
// DOCUMENTED DEVIATION from upstream (easybib flow): a detached ApiParagraph carries paragraph properties
// (SetTabs/SetJc/...) and paragraph-wide character properties (SetBold/...). Upstream inserts such a
// paragraph as a NEW block (word/apiBuilder.js:8088-8200). This host instead inserts into the current
// paragraph at the caret and then applies the paragraph properties to the paragraph that now holds the
// text, plus the character properties to that paragraph's mark. That keeps every pre-existing InsertContent
// behaviour (selection replacement, run formatting, one Undo) unchanged while making the properties land
// on a real paragraph. Block-vs-inline (a brand-new paragraph) is NOT modelled; recorded under MLR-55.
void insertRunsAtCaret(const std::string& sessionKey, const JsonValue& segments,
                       const JsonValue* paraProps, const JsonValue* charProps)
{
    // The controller's view cursor carries the user's caret/selection; clone a model cursor from it
    // so moving the clone does not hijack the visible selection.
    Reference<css::frame::XModel> model = sessionModel();
    Reference<css::frame::XController> controller = model->getCurrentController();
    if (!controller.is())
        throw std::runtime_error("the document has no controller");
    Reference<css::text::XTextViewCursorSupplier> supplier(controller, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("the controller has no text view cursor (not a text document)");
    Reference<css::text::XTextViewCursor> view = supplier->getViewCursor();
    Reference<css::text::XTextRange> caret(view, UNO_QUERY);
    if (!caret.is())
        throw std::runtime_error("view cursor is not a text range");
    Reference<css::text::XText> body = view->getText();
    Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(caret);
    if (!cursor.is())
        throw std::runtime_error("cannot clone a cursor at the caret");
    insertSegmentsAt(body, cursor, segments);
    const bool applyPara = paraProps && paraProps->isObject() && !paraProps->object.empty();
    const bool applyChar = charProps && charProps->isObject() && !charProps->object.empty();
    if (!applyPara && !applyChar)
        return;
    // The paragraph that now holds the inserted runs: select its whole text. Collapse first: a cursor
    // cloned from the view cursor may sit mid-paragraph, and gotoStartOfParagraph(extend=true) would then
    // EXTEND back to the caret (not jump to the paragraph start), leaving a partial span -- and an EMPTY
    // span when the caret is at the paragraph end (exactly easybib's AddText-then-InsertContent shape).
    // Measured on 25.8.7.3: collapseToEnd + gotoStartOfParagraph(false) always selects the whole paragraph,
    // so both the paragraph and the paragraph-wide character properties reach every run and the mark.
    Reference<css::text::XParagraphCursor> paraCursor(cursor, UNO_QUERY);
    if (!paraCursor.is())
        throw std::runtime_error("the text cursor is not a paragraph cursor");
    paraCursor->collapseToEnd();
    paraCursor->gotoStartOfParagraph(false);
    paraCursor->gotoEndOfParagraph(true);
    Reference<css::beans::XPropertySet> set(
        Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW), UNO_QUERY_THROW);
    // Paragraph properties first (ParaTabStops/ParaAdjust/...); the range is inside one paragraph so the
    // XPropertySet is that paragraph's. Then the paragraph-wide character properties on the same range so
    // they reach every run and the mark (upstream SetApplyToAll ParaTextPr).
    if (applyPara)
        applyParagraphProperties(set, *paraProps);
    if (applyChar)
        applyTextPropertySet(set, *charProps);
}

// Child portions of one Writer paragraph, as the XTextRange of each portion. Writer merges
// adjacent same-format text into one portion, so this count differs from ONLYOFFICE's logical
// Content length; MLR-28 records that limit for AddElement, and GetElementsCount/GetElement
// inherit it (the shim answers with exactly these indexes).
std::vector<Reference<css::text::XTextRange>> writerParagraphChildren(
    const Reference<css::text::XTextRange>& paragraph)
{
    std::vector<Reference<css::text::XTextRange>> children;
    Reference<css::container::XEnumerationAccess> access(paragraph, UNO_QUERY_THROW);
    Reference<css::container::XEnumeration> en = access->createEnumeration();
    while (en->hasMoreElements())
        children.push_back(Reference<css::text::XTextRange>(en->nextElement(), UNO_QUERY_THROW));
    return children;
}

// Mirror of goRightChecked for the walk-back in pass 2. goLeft has the same sal_Int16 signature, so a
// block longer than 32767 cursor positions would otherwise narrow silently and leave pass 2 formatting
// the wrong range.
void goLeftChecked(const Reference<css::text::XTextCursor>& cursor, sal_Int32 count, bool expand)
{
    if (count < 0)
        throw std::runtime_error("internal: negative cursor step");
    sal_Int32 remaining = count;
    while (remaining > 0)
    {
        const sal_Int32 step = std::min<sal_Int32>(remaining, std::numeric_limits<sal_Int16>::max());
        if (!cursor->goLeft(static_cast<sal_Int16>(step), expand))
            throw std::runtime_error("cannot step back over the inserted block");
        remaining -= step;
    }
}

// Resolves the UTF-16 offsets [start, end) of one body paragraph to the two cursor positions that
// select exactly that text (ApiParagraph.GetRange + .Select, MLR-67/68).
//
// A character offset is NOT a cursor step: an inline AS_CHARACTER frame occupies one cursor position and
// zero characters, and a surrogate pair occupies one position and two UTF-16 code units. So the walk is
// done over the paragraph's TEXT portions, which carry the characters and exclude frames: for each
// position inside a text portion the step count equals the number of Unicode scalars before it. An
// endpoint that splits a surrogate pair is refused (it addresses half a character). A frame strictly
// inside the range is refused: no contiguous Writer selection can cover both surrounding texts without
// also selecting the image, so silently selecting it would replace text the caller did not name. A range
// that ends exactly on the body end is the paragraph end mark, which is allowed.
std::pair<Reference<css::text::XTextRange>, Reference<css::text::XTextRange>> paragraphRangeEndpoints(
    const Reference<css::text::XText>& body, const Reference<css::text::XTextRange>& paragraph,
    sal_Int32 start, sal_Int32 end)
{
    if (start < 0 || end < start || end > paragraph->getString().getLength())
        throw std::runtime_error("range selection offset out of range");

    // Children are text ranges (a Text portion is an XTextRange; it is NOT an XText, so only its
    // getStart()/getEnd() and getString() are used here). A zero-width child (an inline frame)
    // contributes no UTF-16 units.
    const auto children = writerParagraphChildren(paragraph);
    auto resolve = [&](sal_Int32 offset) -> Reference<css::text::XTextRange> {
        if (children.empty())
        {
            // An empty paragraph has no text portion; the only position is its start.
            if (offset != 0)
                throw std::runtime_error("range selection offset out of range");
            return paragraph;
        }
        sal_Int32 consumed = 0; // UTF-16 units already covered by earlier portions
        for (const auto& child : children)
        {
            const rtl::OUString s = child->getString();
            if (s.isEmpty())
            {
                // A zero-width portion (an inline frame): it adds no units. An endpoint exactly on it
                // resolves to the next text portion's start; the strict-inside check below refuses a
                // range that would have to span it.
                continue;
            }
            const sal_Int32 portionLength = s.getLength();
            if (offset <= consumed + portionLength)
            {
                const sal_Int32 within = offset - consumed;
                // Count Unicode scalars into the portion, refusing an offset that splits a surrogate pair.
                sal_Int32 step = 0;
                for (sal_Int32 i = 0; i < within; ++i)
                {
                    const sal_Unicode c = s[i];
                    if (c >= 0xD800 && c <= 0xDBFF)
                    {
                        if (i + 1 >= within || i + 1 >= portionLength || s[i + 1] < 0xDC00 || s[i + 1] > 0xDFFF)
                            throw std::runtime_error("range offset splits a surrogate pair");
                        ++i; // consume the low surrogate with its high surrogate
                    }
                    ++step;
                }
                Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(child->getStart());
                if (!cursor.is())
                    throw std::runtime_error("cannot create a cursor on the paragraph");
                goRightChecked(cursor, step, false);
                return Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW);
            }
            consumed += portionLength;
        }
        if (offset == consumed)
        {
            // Exactly the paragraph end: select from the end of the last text portion.
            Reference<css::text::XTextCursor> cursor =
                body->createTextCursorByRange(children.back()->getEnd());
            return Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW);
        }
        throw std::runtime_error("range selection offset out of range");
    };

    // A frame strictly between the endpoints cannot be selected around; refuse rather than cover it.
    {
        sal_Int32 consumed = 0;
        for (const auto& child : children)
        {
            const rtl::OUString s = child->getString();
            if (s.isEmpty() && consumed > start && consumed < end)
                throw std::runtime_error(
                    "range spans an inline object; select the text either side of it separately");
            consumed += s.getLength();
        }
    }

    return {resolve(start), resolve(end)};
}

// Resolves the target of a character-property read and returns it as one JSON object of live
// document values. `target` is null (the current Writer selection), {kind:"paragraph", index},
// or {kind:"child", index, child} (one portion of a paragraph = one run-like element, what
// GetElement(i).GetTextPr() needs). All values come from getPropertyValue; a mixed-format target
// answers null for each differing property, matching upstream's Compare-based `undefined`.
//
// A paragraph target reads the paragraph END. Measured on 25.8.7.3: the paragraph enumeration
// range itself reports its range-START properties (the first portion, 100/12), while getEnd()
// reports the paragraph mark (the bold/20pt set after the last portion). Upstream
// ApiParagraph.GetTextPr() returns Paragraph.TextPr.Value (the mark), so getEnd() is the match.
std::string getTextPrJson(const std::string& sessionKey, const JsonValue& target)
{
    Reference<css::text::XTextRange> range;
    if (target.kind == JsonValue::Kind::Null)
    {
        range = writerSelection(sessionKey);
    }
    else if (target.isObject())
    {
        const JsonValue* kind = target.get("kind");
        const JsonValue* index = target.get("index");
        if (!kind || !kind->isString() || !index || index->kind != JsonValue::Kind::Number)
            throw std::runtime_error("getTextPr target needs kind and index");
        const auto paras = writerParagraphs();
        const double pn = index->number;
        if (!(pn >= 0.0) || pn >= static_cast<double>(paras.size()))
            throw std::runtime_error("paragraph index out of range");
        const size_t paragraphIndex = static_cast<size_t>(pn);
        if (kind->str == "paragraph")
        {
            range = paras[paragraphIndex]->getEnd();
        }
        else if (kind->str == "child")
        {
            const JsonValue* child = target.get("child");
            if (!child || child->kind != JsonValue::Kind::Number)
                throw std::runtime_error("getTextPr child target needs a child index");
            const auto children = writerParagraphChildren(paras[paragraphIndex]);
            const double cn = child->number;
            if (!(cn >= 0.0) || cn >= static_cast<double>(children.size()))
                throw std::runtime_error("child index out of range");
            range = children[static_cast<size_t>(cn)];
        }
        else
            throw std::runtime_error("unknown getTextPr target kind: " + kind->str);
    }
    else
        throw std::runtime_error("getTextPr needs null or an object target");

    Reference<css::beans::XPropertySet> set(range, UNO_QUERY);
    if (!set.is())
        throw std::runtime_error("the text range does not support character properties");
    Reference<css::beans::XPropertyState> state(range, UNO_QUERY);
    return getTextPrJsonFromSet(set, state);
}

// Serialises the character-property set of any XPropertySet (a text range, a run portion, or an
// ApiStyle object). A style object has no mixed state, so callers pass an empty PropertyState.
std::string getTextPrJsonFromSet(const Reference<css::beans::XPropertySet>& set,
                                 const Reference<css::beans::XPropertyState>& state)
{
    std::string out = "{";
    out += readTextProperty(set, state, "CharWeight", "bold");
    out += "," + readTextProperty(set, state, "CharPosture", "italic");
    out += "," + readTextProperty(set, state, "CharHeight", "fontSize");
    out += "," + readTextProperty(set, state, "CharFontName", "fontFamily");
    out += "," + readTextProperty(set, state, "CharColor", "color");
    out += "," + readTextProperty(set, state, "CharUnderline", "underline");
    out += "," + readTextProperty(set, state, "CharStrikeout", "strikeout");
    out += "," + readTextProperty(set, state, "CharStrikeout", "doubleStrikeout");
    out += "," + readTextProperty(set, state, "CharCaseMap", "caps");
    out += "," + readTextProperty(set, state, "CharCaseMap", "smallCaps");
    out += "," + readTextProperty(set, state, "CharKerning", "spacing");
    out += "}";
    return out;
}

constexpr std::pair<const char*, const char*> kParaDistances[] = {
    {"spacingBefore", "ParaTopMargin"}, {"spacingAfter", "ParaBottomMargin"},
    {"indLeft", "ParaLeftMargin"}, {"indRight", "ParaRightMargin"},
    {"indFirstLine", "ParaFirstLineIndent"}
};
constexpr std::pair<const char*, sal_Int16> kParaAlignments[] = {
    {"left", css::style::ParagraphAdjust_LEFT}, {"right", css::style::ParagraphAdjust_RIGHT},
    {"center", css::style::ParagraphAdjust_CENTER}, {"both", css::style::ParagraphAdjust_BLOCK}
};
// Paragraph-flow keys are written by the dedicated block after the distance loop, because they need
// per-key validation (a LineSpacing struct, an inverted boolean, a 1-based outline level). Skipping them
// here is what routes them to that handler; the distance loop would otherwise reject them as unknown.
constexpr const char* kParaFlowKeys[] = {"spacingLineValue", "spacingLineRule", "keepNext", "keepLines",
                                         "outlineLvl"};

Reference<css::beans::XPropertySet> paragraphPropertySet(const std::string& sessionKey,
                                                         const JsonValue& target)
{
    if (!Reference<css::text::XTextDocument>(sessionModel(), UNO_QUERY).is())
        throw std::runtime_error("paragraph properties are Writer-only");
    if (target.kind == JsonValue::Kind::Null)
        return Reference<css::beans::XPropertySet>(writerSelection(sessionKey)->getStart(), UNO_QUERY_THROW);
    const JsonValue* kind = target.get("kind");
    const JsonValue* index = target.get("index");
    if (!kind || !kind->isString() || kind->str != "paragraph"
        || !index || index->kind != JsonValue::Kind::Number)
        throw std::runtime_error("paragraph properties need null or a paragraph index target");
    const auto paragraphs = writerParagraphs();
    const double n = index->number;
    if (!(n >= 0.0) || n >= static_cast<double>(paragraphs.size()) || std::floor(n) != n)
        throw std::runtime_error("paragraph index out of range");
    return Reference<css::beans::XPropertySet>(paragraphs[static_cast<size_t>(n)], UNO_QUERY_THROW);
}

void applyParagraphProperties(const Reference<css::beans::XPropertySet>& set, const JsonValue& props)
{
    if (!props.isObject())
        throw std::runtime_error("paragraph properties must be an object");
    std::vector<std::pair<const char*, Any>> changes;
    for (const auto& [key, value] : props.object)
    {
        if (std::find(std::begin(kParaFlowKeys), std::end(kParaFlowKeys), key) != std::end(kParaFlowKeys))
            continue;
        // tabStops (MLR-54) is written by its own block below: it is a sequence<TabStop>, not one scalar.
        if (key == "tabStops")
            continue;
        if (key == "jc")
        {
            const auto match = std::find_if(std::begin(kParaAlignments), std::end(kParaAlignments),
                                            [&](const auto& item) { return item.first == value.str; });
            if (!value.isString() || match == std::end(kParaAlignments))
                throw std::runtime_error("jc must be left, right, center or both");
            changes.emplace_back("ParaAdjust", Any(match->second));
            continue;
        }
        if (key == "style")
        {
            // MLR-52: ApiParagraph/ApiParaPr.SetStyle writes Writer's ParaStyleName. "" is Writer's
            // default style (measured as "Standard" on 25.8.7.3) and clears the style; a JSON null is skipped (the shim normalises
            // null/undefined to "" before it reaches here, so a skipped null never means "no change").
            if (value.kind == JsonValue::Kind::Null)
                continue;
            if (!value.isString())
                throw std::runtime_error("style must be a string or null");
            changes.emplace_back("ParaStyleName", Any(utf8ToOUString(value.str)));
            continue;
        }
        const auto match = std::find_if(std::begin(kParaDistances), std::end(kParaDistances),
                                        [&](const auto& item) { return item.first == key; });
        if (match == std::end(kParaDistances))
            throw std::runtime_error("unknown paragraph property: " + key);
        const double converted = std::round(value.number * kHundredthMillimetersPerTwip);
        if (value.kind != JsonValue::Kind::Number || !std::isfinite(converted)
            || converted < std::numeric_limits<sal_Int32>::min()
            || converted > std::numeric_limits<sal_Int32>::max())
            throw std::runtime_error(key + " must be a representable number of twips");
        changes.emplace_back(match->second, Any(static_cast<sal_Int32>(converted)));
    }
    for (const auto& [property, value] : changes)
        set->setPropertyValue(utf8ToOUString(property), value);

    // Paragraph-flow members (MLR-48), measured on 25.8.7.3. These are validated and written on their own
    // because ParaLineSpacing is a struct and OutlineLevel is 1-based; see the table in PLAN_NEXT item 72.
    if (const JsonValue* keep = props.get("keepNext"))
    {
        if (keep->kind != JsonValue::Kind::Bool)
            throw std::runtime_error("keepNext must be a boolean");
        set->setPropertyValue(utf8ToOUString("ParaKeepTogether"), Any(keep->boolean));
    }
    if (const JsonValue* keep = props.get("keepLines"))
    {
        // ONLYOFFICE KeepLines is "do not split this paragraph"; Writer models that as ParaSplit == false.
        if (keep->kind != JsonValue::Kind::Bool)
            throw std::runtime_error("keepLines must be a boolean");
        set->setPropertyValue(utf8ToOUString("ParaSplit"), Any(!keep->boolean));
    }
    if (const JsonValue* lvl = props.get("outlineLvl"))
    {
        // SetOutlineLvl(1..9) maps identity to Writer's 1-based OutlineLevel; null/absent clears to 0.
        sal_Int16 level = 0;
        if (lvl->kind != JsonValue::Kind::Null)
        {
            if (lvl->kind != JsonValue::Kind::Number || std::floor(lvl->number) != lvl->number
                || lvl->number < 1.0 || lvl->number > 9.0)
                throw std::runtime_error("outlineLvl must be an integer 1..9 or null");
            level = static_cast<sal_Int16>(lvl->number);
        }
        set->setPropertyValue(utf8ToOUString("OutlineLevel"), Any(level));
    }
    if (const JsonValue* nLine = props.get("spacingLineValue"))
    {
        const JsonValue* rule = props.get("spacingLineRule");
        if (!rule || !rule->isString() || nLine->kind != JsonValue::Kind::Number
            || !std::isfinite(nLine->number))
            throw std::runtime_error("spacingLineValue needs a finite number and a spacingLineRule");
        css::style::LineSpacing spacing;
        double height = 0.0;
        if (rule->str == "auto")
        {
            // nLine is 240ths of a line; Writer's persistent Height is a percentage (100 = 1 line).
            spacing.Mode = css::style::LineSpacingMode::PROP;
            height = std::round(nLine->number * 100.0 / 240.0);
        }
        else if (rule->str == "atLeast" || rule->str == "exact")
        {
            // nLine is TWIPS; Writer's persistent Height is 1/100 mm (measured: 360 twips -> 635).
            spacing.Mode = rule->str == "atLeast" ? css::style::LineSpacingMode::MINIMUM
                                                  : css::style::LineSpacingMode::FIX;
            height = std::round(nLine->number * kHundredthMillimetersPerTwip);
        }
        else
            throw std::runtime_error("spacingLineRule must be auto, atLeast or exact");
        // UNO accepts Height<=0 (it would write a negative/zero ODF line height); clamp to 1/100 mm.
        height = std::max(1.0, std::min(height, 32767.0));
        spacing.Height = static_cast<sal_Int16>(height);
        set->setPropertyValue(utf8ToOUString("ParaLineSpacing"), Any(spacing));
    }
    // Paragraph tab stops (MLR-54), MEASURED on 25.8.7.3. ApiParaPr.SetTabs(aPos, aVal) sends the packed
    // array as {tabStops:[{pos:<twips>, val:"left|center|right|decimal"}]}. Writer's ParaTabStops is a
    // sequence<css::style::TabStop> whose Position is in 1/100 mm (centi-mm): 4320 twips -> 7620, 7200 ->
    // 12700, i.e. exactly round(twips * 2540/1440). DecimalChar/FillChar are not modelled (0, i.e. none),
    // because SetTabs carries only pos+val upstream too. A JSON null clears the stops (an empty sequence).
    if (const JsonValue* tabs = props.get("tabStops"))
    {
        if (tabs->kind == JsonValue::Kind::Null)
        {
            set->setPropertyValue(utf8ToOUString("ParaTabStops"),
                                  Any(Sequence<css::style::TabStop>()));
        }
        else
        {
            if (!tabs->isArray())
                throw std::runtime_error("tabStops must be an array of {pos,val} objects");
            Sequence<css::style::TabStop> stops(static_cast<sal_Int32>(tabs->array.size()));
            sal_Int32 i = 0;
            for (const JsonValue& item : tabs->array)
            {
                if (!item.isObject())
                    throw std::runtime_error("each tabStop must be an object with pos and val");
                const JsonValue* pos = item.get("pos");
                const JsonValue* val = item.get("val");
                if (!pos || pos->kind != JsonValue::Kind::Number || !std::isfinite(pos->number))
                    throw std::runtime_error("tabStop pos must be a finite number of twips");
                if (!val || !val->isString())
                    throw std::runtime_error("tabStop val must be left, center, right or decimal");
                css::style::TabAlign align;
                if (val->str == "left")
                    align = css::style::TabAlign_LEFT;
                else if (val->str == "center")
                    align = css::style::TabAlign_CENTER;
                else if (val->str == "right")
                    align = css::style::TabAlign_RIGHT;
                else if (val->str == "decimal")
                    align = css::style::TabAlign_DECIMAL;
                else
                    throw std::runtime_error("tabStop val must be left, center, right or decimal");
                const double converted = std::round(pos->number * kHundredthMillimetersPerTwip);
                if (!std::isfinite(converted) || converted < std::numeric_limits<sal_Int32>::min()
                    || converted > std::numeric_limits<sal_Int32>::max())
                    throw std::runtime_error("tabStop pos is not a representable distance");
                stops[i].Position = static_cast<sal_Int32>(converted);
                stops[i].Alignment = align;
                stops[i].DecimalChar = 0;
                stops[i].FillChar = 0;
                ++i;
            }
            set->setPropertyValue(utf8ToOUString("ParaTabStops"), Any(stops));
        }
    }
}

std::string getParaPropsJson(const Reference<css::beans::XPropertySet>& set)
{
    std::string out = "{";
    const auto read = [&](const char* property) -> Any {
        try { return set->getPropertyValue(utf8ToOUString(property)); }
        catch (const css::uno::Exception&) { return {}; }
    };
    const auto append = [&](const char* key, const std::string& value) {
        if (out.size() > 1)
            out += ",";
        out += quoteJson(key) + ":" + value;
    };
    sal_Int16 adjustment;
    if (read("ParaAdjust") >>= adjustment)
        for (const auto& [key, value] : kParaAlignments)
            if (value == adjustment)
                append("jc", quoteJson(key));
    for (const auto& [key, property] : kParaDistances)
    {
        sal_Int32 distance;
        if (read(property) >>= distance)
            append(key, std::to_string(std::lround(distance / kHundredthMillimetersPerTwip)));
    }
    bool keep;
    if (read("ParaKeepTogether") >>= keep)
        append("keepNext", keep ? "true" : "false");
    if (read("ParaSplit") >>= keep)
        append("keepLines", keep ? "false" : "true");
    sal_Int16 outline;
    if (read("OutlineLevel") >>= outline)
        append("outlineLvl", outline > 0 ? std::to_string(outline) : "null");
    // MLR-52: the paragraph style round-trips through ParaStyleName. An empty name is Writer's default
    // style ("Standard" on 25.8.7.3), so the key is omitted and a fresh paragraph's props have no `style` entry.
    rtl::OUString styleName;
    if (read("ParaStyleName") >>= styleName)
    {
        const std::string name = utf8FromOUString(styleName);
        if (!name.empty())
            append("style", quoteJson(name));
    }
    css::style::LineSpacing line;
    if (read("ParaLineSpacing") >>= line)
    {
        const char* rule = line.Mode == css::style::LineSpacingMode::PROP     ? "auto"
                           : line.Mode == css::style::LineSpacingMode::MINIMUM ? "atLeast"
                           : line.Mode == css::style::LineSpacingMode::FIX     ? "exact"
                                                                               : nullptr;
        if (rule)
        {
            const double value = std::string(rule) == "auto"
                                     ? std::round(line.Height * 240.0 / 100.0)
                                     : std::round(line.Height / kHundredthMillimetersPerTwip);
            append("spacingLineValue", std::to_string(static_cast<long long>(value)));
            append("spacingLineRule", quoteJson(rule));
        }
    }
    // MLR-54: read the custom tab stops back as {pos:<twips>, val:"left|center|right|decimal"} in the same
    // order they are stored. Writer stores Position in 1/100 mm, so undo the measured twips conversion. Only
    // the four alignments SetTabs can write are reported; any other stored alignment is skipped rather than
    // mislabelled. The key is omitted when the sequence is empty, so a fresh paragraph carries no tabStops.
    Sequence<css::style::TabStop> tabStops;
    if ((read("ParaTabStops") >>= tabStops) && tabStops.getLength() > 0)
    {
        std::string stops = "[";
        for (const auto& stop : tabStops)
        {
            const char* value = stop.Alignment == css::style::TabAlign_LEFT     ? "left"
                                : stop.Alignment == css::style::TabAlign_CENTER ? "center"
                                : stop.Alignment == css::style::TabAlign_RIGHT  ? "right"
                                : stop.Alignment == css::style::TabAlign_DECIMAL ? "decimal"
                                                                                : nullptr;
            if (!value)
                continue;
            if (stops.size() > 1)
                stops += ",";
            stops += "{\"pos\":" + std::to_string(std::lround(stop.Position / kHundredthMillimetersPerTwip))
                     + ",\"val\":" + quoteJson(value) + "}";
        }
        stops += "]";
        if (stops != "[]")
            append("tabStops", stops);
    }
    return out + "}";
}

// ---- ApiStyle (MLR-49) ------------------------------------------------------------------------------
// ONLYOFFICE styles are a document-global named catalogue split into paragraph ("paragraph") and
// character ("run") families. Writer exposes both as XStyleFamilies containers of XStyle objects;
// the style object itself supports the same Char*/Para* properties as a text range, so the two
// existing property owners are reused rather than a third conversion table.
//
// Measured on 25.8.7.3: the global ServiceManager returns an empty reference for
// "com.sun.star.style.ParagraphStyle"; only the document's XMultiServiceFactory creates one. A
// paragraph style is a pure "Apply Styles: <name>" Undo and a style-property edit is
// "Change style: <name>"; the command's surrounding Undo context coalesces them into one action.
// The style family itself is the type oracle, so getStyle/type cannot disagree with where the
// style lives.
Reference<css::container::XNameAccess> writerStyleFamilies()
{
    Reference<css::frame::XModel> model = sessionModel();
    if (!Reference<css::text::XTextDocument>(model, UNO_QUERY).is())
        throw std::runtime_error("styles are Writer-only");
    Reference<css::style::XStyleFamiliesSupplier> supplier(model, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("the document has no style families");
    return supplier->getStyleFamilies();
}

// Family name for an ONLYOFFICE style type. ONLYOFFICE's table/numbering styles are not mapped:
// this host has no table style model, and a silent fallback would write the wrong family.
const char* styleFamilyName(const JsonValue& type)
{
    if (!type.isString())
        throw std::runtime_error("style type must be a string");
    if (type.str == "paragraph")
        return "ParagraphStyles";
    if (type.str == "run")
        return "CharacterStyles";
    throw std::runtime_error("style type must be \"paragraph\" or \"run\"");
}

const char* styleTypeName(const char* family)
{
    return std::string(family) == "ParagraphStyles" ? "paragraph" : "run";
}

// The style family that contains ``name``, or null. A name may exist in at most one mapped family.
std::optional<std::pair<const char*, Reference<css::style::XStyle>>> findStyle(const std::string& name)
{
    const auto families = writerStyleFamilies();
    for (const char* familyName : {"ParagraphStyles", "CharacterStyles"})
    {
        Reference<css::container::XNameContainer> family(
            families->getByName(utf8ToOUString(familyName)), UNO_QUERY);
        if (!family.is())
            continue;
        const auto key = utf8ToOUString(name);
        if (family->hasByName(key))
            return std::make_pair(familyName, Reference<css::style::XStyle>(
                                                  family->getByName(key), UNO_QUERY_THROW));
    }
    return std::nullopt;
}

Reference<css::style::XStyle> requireStyle(const std::string& name)
{
    const auto found = findStyle(name);
    if (!found)
        throw std::runtime_error("style not found: " + name);
    return found->second;
}

std::string styleJson(const std::string& name, const char* family)
{
    return "{\"name\":" + quoteJson(name) + ",\"type\":" + quoteJson(styleTypeName(family)) + "}";
}

std::string getStyleJson(const std::string& name)
{
    const auto found = findStyle(name);
    if (!found)
        return "null";
    return styleJson(name, found->first);
}

std::string createStyleJson(const std::string& name, const JsonValue& type)
{
    const char* familyName = styleFamilyName(type);
    const auto families = writerStyleFamilies();
    Reference<css::container::XNameContainer> family(families->getByName(utf8ToOUString(familyName)),
                                                     UNO_QUERY_THROW);
    const auto key = utf8ToOUString(name);
    // Idempotent like upstream CreateStyle: an existing style is returned, never recreated.
    if (family->hasByName(key))
        return styleJson(name, familyName);
    // The global ServiceManager cannot create this service (measured: empty reference); the
    // document's XMultiServiceFactory can.
    Reference<css::lang::XMultiServiceFactory> factory(sessionModel(), UNO_QUERY_THROW);
    const char* service = std::string(familyName) == "ParagraphStyles"
                              ? "com.sun.star.style.ParagraphStyle"
                              : "com.sun.star.style.CharacterStyle";
    const Reference<css::uno::XInterface> created = factory->createInstance(utf8ToOUString(service));
    Reference<css::beans::XPropertySet> properties(created, UNO_QUERY);
    if (!properties.is())
        throw std::runtime_error(std::string("could not create ") + service);
    family->insertByName(key, Any(created));
    return styleJson(name, familyName);
}

void setStyleBasedOn(const std::string& name, const std::string& basedOn)
{
    const auto style = requireStyle(name);
    if (basedOn.empty())
    {
        style->setParentStyle(rtl::OUString());
        return;
    }
    // XStyle::setParentStyle silently accepts a missing parent as an empty parent (measured), so
    // the name is validated first rather than letting a typo silently detach the style.
    requireStyle(basedOn);
    style->setParentStyle(utf8ToOUString(basedOn));
}

std::string getStylePropsJson(const std::string& name)
{
    const auto style = requireStyle(name);
    Reference<css::beans::XPropertySet> set(style, UNO_QUERY_THROW);
    // A style object reports concrete values (no mixed state), so the state reference is empty and
    // every property reads as its stored value.
    const auto text = getTextPrJsonFromSet(set, Reference<css::beans::XPropertyState>());
    return "{\"text\":" + text + ",\"para\":" + getParaPropsJson(set) + "}";
}

void setStyleProps(const std::string& name, const JsonValue& props)
{
    if (!props.isObject())
        throw std::runtime_error("setStyleProps needs an object");
    const auto style = requireStyle(name);
    Reference<css::beans::XPropertySet> set(style, UNO_QUERY_THROW);
    if (const JsonValue* text = props.get("text"))
        applyTextPropertySet(set, *text);
    if (const JsonValue* para = props.get("para"))
        applyParagraphProperties(set, *para);
}

// Index of the body paragraph that contains the view cursor's START, or null when the cursor is
// not inside any enumerated body paragraph (e.g. it sits in a table cell, which the body
// enumeration does not yield as a paragraph). Measured on 25.8.7.3: for a paragraph P and caret C,
// XTextRangeCompare.compareRegionStarts(P->getStart(), C) is 1 when P starts before C, 0 when they
// are the same position, and -1 when P starts after C. So the containing paragraph is the LAST one
// with value >= 0 -- a caret on a paragraph's end mark belongs to that paragraph. Using the
// selection start (not a collapse to either end) matches upstream's "current paragraph where the
// cursor is located" for a multi-paragraph selection and needs no absolute character offsets.
std::string currentParagraphIndex(const std::string& sessionKey)
{
    Reference<css::text::XTextRange> caret = writerSelection(sessionKey);
    Reference<css::text::XText> body = writerBody();
    Reference<css::text::XTextRangeCompare> compare(body, UNO_QUERY);
    if (!compare.is())
        throw std::runtime_error("the text document has no range comparison");
    const auto paras = writerParagraphs();
    std::optional<size_t> found;
    for (size_t i = 0; i < paras.size(); ++i)
    {
        if (compare->compareRegionStarts(paras[i]->getStart(), caret->getStart()) >= 0)
            found = i;
    }
    return found ? std::to_string(*found) : "null";
}

// Inserts runs before the child currently at index `nPos` of paragraph `paragraphIndex`
// (ApiParagraph.AddElement(element, nPos)). Writer merges adjacent same-format text into one portion,
// so a "child" here is one portion of the paragraph; `nPos == portionCount` inserts at the paragraph
// end (append). Measured: seeding an underlined "CD" after plain "AB" yields portions ["AB","CD"],
// and inserting "XY" at child 1 gives "ABXYCD".
// Resolve a JSON argument that must be an in-range paragraph index; throws otherwise.
// The caller guarantees args.array[i] exists and is of Kind::Number (checked with the other args).
size_t paragraphIndexArg(const JsonValue& value)
{
    const auto paras = writerParagraphs();
    const double n = value.number;
    // A fractional index must not be truncated onto a different paragraph.
    if (!std::isfinite(n) || n < 0.0 || n != std::floor(n) || n >= static_cast<double>(paras.size()))
        throw std::runtime_error("paragraph index out of range");
    return static_cast<size_t>(n);
}

// ApiParagraph.RemoveElement(nPos): empty the text of one run-like portion. Upstream removes the content
// element and then CorrectContent() re-adds an empty run, so the paragraph keeps at least one child;
// measured on 25.8.7.3 that is exactly what an empty-text delete of the portion range does (the
// paragraph count is unchanged and the remaining child reads ""). Out of range -> false, no edit.
bool removeParagraphChild(const JsonValue& args)
{
    if (args.array.size() != 2 || args.array[0].kind != JsonValue::Kind::Number
        || args.array[1].kind != JsonValue::Kind::Number)
        throw std::runtime_error("removeChild needs (paragraphIndex, childIndex)");
    const auto paras = writerParagraphs();
    const size_t paragraphIndex = paragraphIndexArg(args.array[0]);
    const double cn = args.array[1].number;
    if (!(cn >= 0.0) || cn != static_cast<double>(static_cast<long>(cn)))
        return false; // not an index: upstream returns false, no edit
    const auto children = writerParagraphChildren(paras[paragraphIndex]);
    const size_t childIndex = static_cast<size_t>(cn);
    if (childIndex >= children.size())
        return false; // out of range: upstream returns false, no edit

    // Empty the portion's text in place. The portion has one contiguous character run, so this is the
    // whole element; Writer keeps a single empty portion (the empty run upstream's CorrectContent adds).
    Reference<css::text::XTextCursor> cursor = writerBody()->createTextCursorByRange(children[childIndex]);
    if (!cursor.is())
        throw std::runtime_error("cannot make a cursor on the paragraph child");
    cursor->setString("");
    return true;
}

// ApiParagraph.RemoveAllElements(): empty every run-like portion. Upstream removes all content and
// CorrectContent() leaves one empty run, which is again what repeated empty-text deletes produce.
bool clearParagraphChildren(const JsonValue& args)
{
    if (args.array.size() != 1 || args.array[0].kind != JsonValue::Kind::Number)
        throw std::runtime_error("clearParagraphChildren needs a paragraph index");
    const auto paras = writerParagraphs();
    const size_t paragraphIndex = paragraphIndexArg(args.array[0]);
    Reference<css::text::XText> body = writerBody();
    // Re-enumerate before each delete: emptying a portion does not change the child count here, but
    // re-reading keeps the handle set current if Writer coalesces adjacent empty portions.
    while (true)
    {
        const auto children = writerParagraphChildren(paras[paragraphIndex]);
        bool emptied = false;
        for (const auto& child : children)
        {
            if (child->getString().isEmpty())
                continue;
            Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(child);
            if (!cursor.is())
                throw std::runtime_error("cannot make a cursor on the paragraph child");
            cursor->setString("");
            emptied = true;
        }
        if (!emptied)
            break;
    }
    return true;
}

// ApiParagraph.Delete() (word/apiBuilder.js:11397): remove the paragraph together with its paragraph
// mark. Measured on 25.8.7.3: XText::removeTextContent(range) on a paragraph's own range deletes the
// text AND the mark, so ALPHA/BRAVO/CHARLIE becomes ALPHA/CHARLIE with exactly ONE Undo action
// ("Delete Paragraphs") that restores it in place. Deleting the ONLY paragraph is a silent no-op, so
// that case must answer false instead of pretending an edit happened. A stale range deletes a
// DIFFERENT paragraph, so the target is always re-resolved from the live index; callers deleting
// several paragraphs must go from the highest index down because each delete shifts the later ones.
bool deleteParagraph(const JsonValue& args)
{
    if (args.array.size() != 1 || args.array[0].kind != JsonValue::Kind::Number)
        throw std::runtime_error("deleteParagraph needs a paragraph index");
    const auto paras = writerParagraphs();
    if (paras.size() <= 1)
        return false; // the only paragraph cannot be removed: Writer ignores it, upstream returns true
    const size_t paragraphIndex = paragraphIndexArg(args.array[0]);
    Reference<css::text::XText> body = writerBody();
    // removeTextContent joins the Undo context CommandEngine::run already opened, so the whole
    // command is still one Undo action.
    body->removeTextContent(
        Reference<css::text::XTextContent>(paras[paragraphIndex], UNO_QUERY_THROW));
    return true;
}

// ApiDocument.Push(oParagraph) (word/apiBuilder.js:6773): append one detached paragraph as a new
// block at the END of the Writer body. The break is inserted at the body's own end and the new
// paragraph is re-resolved from the live enumeration, so the append lands after any trailing table
// (measured: a paragraph/table/paragraph document grows by one paragraph at the very end, never
// inside or before the table). An empty paragraph still appends the paragraph, matching upstream
// ("an empty detached paragraph is still one block"). `paraProps` mirrors the six MLR-42 properties
// cvbuilder sets on a detached paragraph before pushing it; `null` means "keep Writer's defaults".
// The whole append joins the Undo context CommandEngine::run already opened, so a callCommand stays
// ONE Undo action (measured title `Plugin command #N`), and one undo removes the paragraph again.
void appendParagraph(const std::string& /*sessionKey*/, const JsonValue& args)
{
    // args: [segments, paraProps | null, charProps | null]. An empty segments array is a valid empty
    // paragraph. charProps (optional, MLR-51) are paragraph-wide character properties applied AFTER the
    // runs so a detached paragraph's SetBold/SetColor/... survive the Push: they cover every run and the
    // mark, exactly like the live writer.setParagraphTextPr op.
    if ((args.array.size() != 2 && args.array.size() != 3) || !args.array[0].isArray())
        throw std::runtime_error("appendParagraph needs (segments, paraProps[, charProps])");
    const JsonValue& segments = args.array[0];
    const JsonValue& paraProps = args.array[1];
    if (paraProps.kind != JsonValue::Kind::Null && !paraProps.isObject())
        throw std::runtime_error("appendParagraph paragraph properties must be an object or null");
    const JsonValue* charProps = args.array.size() == 3 ? &args.array[2] : nullptr;
    if (charProps && charProps->kind != JsonValue::Kind::Null && !charProps->isObject())
        throw std::runtime_error("appendParagraph character properties must be an object or null");

    Reference<css::text::XText> body = writerBody();
    // Insert the paragraph mark at the body's own end. This is the ONE new paragraph; after it the
    // body enumeration's last entry is the paragraph we format and fill.
    Reference<css::text::XTextRange> bodyEnd = body->getEnd();
    Reference<css::text::XTextCursor> breakCursor = body->createTextCursorByRange(bodyEnd);
    if (!breakCursor.is())
        throw std::runtime_error("cannot make a cursor at the end of the body");
    body->insertControlCharacter(Reference<css::text::XTextRange>(breakCursor, UNO_QUERY_THROW),
                                 css::text::ControlCharacter::PARAGRAPH_BREAK, false);

    // Re-resolve the new paragraph. It is the last body paragraph, whatever came before it.
    const auto paras = writerParagraphs();
    if (paras.empty())
        throw std::runtime_error("the body has no paragraph to fill");
    const Reference<css::text::XTextRange> paragraph = paras.back();

    // Paragraph formatting first, while the paragraph is still empty: Writer applies a paragraph
    // property to the mark that is currently there, so an empty paragraph takes it with no spill.
    if (paraProps.isObject() && !paraProps.object.empty())
    {
        Reference<css::beans::XPropertySet> set(paragraph, UNO_QUERY_THROW);
        applyParagraphProperties(set, paraProps);
    }

    // Then the runs (insertSegmentsAt's two passes: text, then per-run character properties).
    if (!segments.array.empty())
    {
        Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(paragraph->getStart());
        if (!cursor.is())
            throw std::runtime_error("cannot make a cursor at the new paragraph");
        insertSegmentsAt(body, cursor, segments);
    }

    // Finally the paragraph-wide character properties (SetBold/SetColor/... on the detached paragraph).
    // Applied on the paragraph range itself so they reach every run and the mark; runs that carried their
    // own character properties are overwritten for the keys the paragraph set, which is what upstream's
    // SetApplyToAll ParaTextPr does. Inserting the text first means the write covers it (measured).
    if (charProps && charProps->isObject() && !charProps->object.empty())
    {
        Reference<css::beans::XPropertySet> set(paragraph, UNO_QUERY_THROW);
        applyTextPropertySet(set, *charProps);
    }
}

bool insertRunAtChild(const std::string& /*sessionKey*/, const JsonValue& args)
{
    // args: [paragraphIndex, nPos | null, segments]. A null nPos means "append at the paragraph end".
    if (args.array.size() != 3 || args.array[0].kind != JsonValue::Kind::Number || !args.array[2].isArray())
        throw std::runtime_error("insertRunAt needs (paragraphIndex, nPos, segments)");
    const double pn = args.array[0].number;
    const auto paras = writerParagraphs();
    if (!(pn >= 0.0) || pn >= static_cast<double>(paras.size()))
        throw std::runtime_error("paragraph index out of range");
    const size_t paragraphIndex = static_cast<size_t>(pn);

    // Collect the paragraph's child portions (same enumeration the caret insert uses per paragraph).
    const auto children = writerParagraphChildren(paras[paragraphIndex]);
    const JsonValue& posArg = args.array[1];
    bool append = posArg.kind == JsonValue::Kind::Null;
    size_t nPos = children.size();
    if (!append)
    {
        if (posArg.kind != JsonValue::Kind::Number || !(posArg.number >= 0.0)
            || posArg.number != static_cast<double>(static_cast<long>(posArg.number)))
            return false; // not an index: upstream AddElement returns false, no edit
        nPos = static_cast<size_t>(posArg.number);
        if (nPos > children.size())
            return false; // out of range: upstream returns false, no edit
    }

    Reference<css::text::XText> body = writerBody();
    // Insertion point: the start of child `nPos`, or the paragraph end when nPos == children.size().
    Reference<css::text::XTextRange> anchor =
        (nPos < children.size()) ? children[nPos] : paras[paragraphIndex]->getEnd();
    Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(anchor);
    if (!cursor.is())
        throw std::runtime_error("cannot make a cursor at the insertion point");
    // createTextCursorByRange on a child portion selects the whole portion; collapse to its start so
    // the new text lands BEFORE it (measured: inserting at "CD"'s start yields "ABXYCD").
    if (nPos < children.size())
        cursor->collapseToStart();
    insertSegmentsAt(body, cursor, args.array[2]);
    return true;
}
}

// Function-try-block: one top-level handler for every UNO call below. A css::uno::Exception does not derive from
// std::exception, so it is turned into a std::runtime_error carrying the UNO message. The caller is reached from C
// code (QuickJS native function) and must see an ordinary C++ exception.
std::string nativeCall(const std::string& sessionKey, const std::string& name, const std::string& argsJson)
try
{
    g_sessionKey = sessionKey;
    if (name == "writer.insertText")
        return callDocumentMethod(sessionKey, "PasteText", argsJson);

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
        return quoteJson(utf8FromOUString(named->getName()));
    }

    if (name == "calc.selection" || name == "calc.activeCell")
    {
        const auto sheetName = utf8ToOUString(str(0));
        Reference<css::frame::XModel> model = sessionModel();
        const auto controller = model->getCurrentController();
        Reference<css::sheet::XSpreadsheetView> view(controller, UNO_QUERY_THROW);
        const auto activeSheet = view->getActiveSheet();
        Reference<css::container::XNamed> named(activeSheet, UNO_QUERY_THROW);
        if (named->getName() != sheetName)
            throw std::runtime_error("selection requires the active sheet");

        const auto selection = model->getCurrentSelection();
        Reference<css::sheet::XCellRangeAddressable> addressable(selection, UNO_QUERY);
        Reference<css::table::XCellRange> range(selection, UNO_QUERY);
        if (!addressable.is() || !range.is()
            || Reference<css::sheet::XSheetCellRanges>(selection, UNO_QUERY).is())
            throw std::runtime_error("selection must be a single rectangular cell range");

        const auto address = addressable->getRangeAddress();
        Reference<css::sheet::XCellRangeAddressable> activeAddress(activeSheet, UNO_QUERY_THROW);
        if (address.Sheet != activeAddress->getRangeAddress().Sheet)
            throw std::runtime_error("selection requires the active sheet");
        if (address.StartColumn < 0 || address.StartRow < 0)
            throw std::runtime_error("invalid selection bounds");
        const auto size = checkedRangeSize(address);
        if (name == "calc.activeCell")
        {
            requireCommandUndo();
            const auto pos = size.rows == 1 && size.cols == 1 ? address
                : rectangularCursor(controller, activeSheet, address);
            return "[" + std::to_string(pos.StartColumn) + "," + std::to_string(pos.StartRow)
                + "," + quoteJson(g_commandTitle) + "]";
        }
        return jsonBounds(address);
    }

    if (name == "calc.iterationBounds" || name == "calc.clear" || name == "calc.addComment"
        || name == "calc.getNumberFormat" || name == "calc.setNumberFormat" || name == "calc.setFontName")
    {
        rtl::OUString comment;
        if (name == "calc.addComment")
        {
            if (args.array.size() != 4)
                throw std::runtime_error("addComment requires four string arguments");
            requireCommandUndo();
            const auto title = str(2);
            // A range captured from the active cell carries its command title; a plain GetRange sends
            // an empty title and is validated only by the editable-cell + unlocked-command guards.
            if (!title.empty() && title != g_commandTitle)
                throw std::runtime_error("comment target is from a different command");
            comment = utf8ToOUString(str(3));
            if (comment.isEmpty())
                throw std::runtime_error("comment text must not be empty");
        }
        const auto sheet = sheetByName(str(0));
        auto range = rangeOf(sheet, str(1));
        auto address = Reference<css::sheet::XCellRangeAddressable>(range, UNO_QUERY_THROW)->getRangeAddress();
        const auto sheetAddress = Reference<css::sheet::XCellRangeAddressable>(sheet, UNO_QUERY_THROW)->getRangeAddress();
        if (address.Sheet != sheetAddress.Sheet || address.StartColumn < 0 || address.StartRow < 0)
            throw std::runtime_error("invalid cell range for sheet");
        RangeSize size = checkedRangeSize(address);
        // ONLYOFFICE anchors a comment on the range's top-left cell (cell/apiBuilder.js:12444-12445),
        // so a multi-cell range is reduced to that one cell before the single-cell and edit guards run.
        if (name == "calc.addComment" && (size.rows != 1 || size.cols != 1))
        {
            range = Reference<css::table::XCellRange>(sheet->getCellRangeByPosition(
                address.StartColumn, address.StartRow, address.StartColumn, address.StartRow), UNO_QUERY_THROW);
            address = Reference<css::sheet::XCellRangeAddressable>(range, UNO_QUERY_THROW)->getRangeAddress();
            size = checkedRangeSize(address);
        }
        if (name == "calc.iterationBounds")
        {
            requireCommandUndo();
            requireUnprotected(sheet);
            if (size.rows * size.cols > 256)
                throw std::runtime_error("iteration exceeds 256 cells");
            return jsonBounds(address);
        }
        if (size.rows != 1 || size.cols != 1)
            throw std::runtime_error("operation requires a single cell");
        if (name != "calc.getNumberFormat")
            requireEditableCell(sheet, range);
        if (name == "calc.addComment")
        {
            Reference<css::sheet::XCellRangesQuery> query(range, UNO_QUERY_THROW);
            if (query->queryContentCells(css::sheet::CellFlags::ANNOTATION)->getCount() != 0)
                throw std::runtime_error("cell already has a comment");

            Reference<css::sheet::XSheetAnnotationsSupplier> supplier(sheet, UNO_QUERY_THROW);
            supplier->getAnnotations()->insertNew(
                css::table::CellAddress(address.Sheet, address.StartColumn, address.StartRow), comment);

            Reference<css::sheet::XSheetAnnotationAnchor> anchor(range->getCellByPosition(0, 0), UNO_QUERY_THROW);
            Reference<css::text::XTextRange> note(anchor->getAnnotation(), UNO_QUERY_THROW);
            // Calc stores paragraph breaks as LF on readback.
            if (note->getString() != comment.replaceAll("\r\n", "\n").replace('\r', '\n'))
                throw std::runtime_error("could not insert comment");
            return "null";
        }
        if (name == "calc.clear")
        {
            namespace Flags = css::sheet::CellFlags;
            constexpr auto clearFlags = Flags::VALUE | Flags::DATETIME | Flags::STRING | Flags::ANNOTATION
                | Flags::FORMULA | Flags::HARDATTR | Flags::STYLES | Flags::EDITATTR; // 383
            Reference<css::sheet::XSheetOperation>(range, UNO_QUERY_THROW)->clearContents(clearFlags);
            return "true";
        }

        Reference<css::beans::XPropertySet> cell(range->getCellByPosition(0, 0), UNO_QUERY_THROW);
        Reference<css::util::XNumberFormatsSupplier> supplier(sessionModel(), UNO_QUERY_THROW);
        const auto formats = supplier->getNumberFormats();
        if (name == "calc.getNumberFormat")
        {
            sal_Int32 key;
            rtl::OUString format;
            if (!(cell->getPropertyValue("NumberFormat") >>= key)
                || !(formats->getByKey(key)->getPropertyValue("FormatString") >>= format))
                throw std::runtime_error("cannot read cell number format");
            return quoteJson(utf8FromOUString(format));
        }
        if (name == "calc.setFontName")
        {
            // ONLYOFFICE ApiRange.SetFontName (cell/apiBuilder.js:11923) sets the cell's font family.
            // It is a single-cell property write through the same guards as SetNumberFormat (MLR-59).
            cell->setPropertyValue(utf8ToOUString("CharFontName"), Any(utf8ToOUString(str(2))));
            return "true";
        }
        const auto format = calcNumberFormatCode(str(2));
        css::util::Date nullDate;
        if (!(supplier->getNumberFormatSettings()->getPropertyValue("NullDate") >>= nullDate)
            || nullDate != css::util::Date(30, 12, 1899))
            throw std::runtime_error("date picker requires the 1899-12-30 Calc date origin");
        const css::lang::Locale locale("en", "US", rtl::OUString());
        sal_Int32 key = formats->queryKey(format, locale, false);
        if (key == -1)
            key = formats->addNew(format, locale);
        cell->setPropertyValue("NumberFormat", Any(key));
        return "true";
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

    // ONLYOFFICE ApiRange.GetFormula (sdkjs cell/apiBuilder.js:11593) on ONE cell: a formula cell answers
    // "=" + its formula; a NON-formula cell answers GetValue2() == the value WITHOUT format (a bare JS
    // number for a numeric cell, the literal string for a text cell, "" for an empty cell). It is NOT
    // XCell.getFormula() for every type: LO's XCell.getFormula() prefixes numeric-looking literal text
    // with an apostrophe (TEXT "007" reads "'007") and doubles an existing one, which upstream never does,
    // and it spells numbers with LO's General formatter (1e20 -> "1E+020") rather than a JS number. So:
    //   - FORMULA: XCell.getFormula(), with LO's matrix spelling "{=...}" normalised to the upstream "=..."
    //     (upstream isFormula() is true for a matrix cell and answers "=" + the token formula, no braces).
    //   - otherwise: the raw cell value through getDataArray (string / double / empty), i.e. GetValue2.
    // Read-only: no undo/edit guards. Only the single-cell form is implemented; a multi-cell range is
    // refused before any data is read (upstream returns a 2-D array, which this host does not build).
    // The Serbian Text Converter reads cells one at a time via ForEach.
    if (name == "calc.getFormula")
    {
        const auto range = rangeOf(str(0), str(1));
        const RangeSize size = checkedRangeSize(range);
        if (size.rows != 1 || size.cols != 1)
            throw std::runtime_error("getFormula requires a single cell");
        Reference<css::table::XCell> cell(range->getCellByPosition(0, 0), UNO_QUERY_THROW);
        if (cell->getType() == css::table::CellContentType_FORMULA)
        {
            ::rtl::OUString formula = cell->getFormula();
            if (formula.startsWith("{") && formula.endsWith("}"))
                formula = formula.copy(1, formula.getLength() - 2); // "{=SUM(A1:A2)}" -> "=SUM(A1:A2)"
            return quoteJson(utf8FromOUString(formula));
        }
        // Non-formula: the raw value, NOT a formatted string. XCell.getFormula() apostrophe-escapes
        // numeric-looking text ("007" -> "'007") and would double an existing apostrophe, so the
        // type-preserving data array is the right owner (MLR-71).
        Reference<css::sheet::XCellRangeData> data(range, UNO_QUERY_THROW);
        const Sequence<Sequence<Any>> rows = data->getDataArray();
        return jsonFromAny(rows[0][0]);
    }

    // Address bounds without reading cell data. Deliberately independent of the command undo context and of
    // protected sheets: ONLYOFFICE's ApiRange.GetRow/GetCol/GetRowsCount/GetColumnsCount are read-only
    // accessors and answer on any sheet, so a getter must not inherit the write preconditions of
    // calc.iterationBounds (which exists to bound ForEach writes).
    if (name == "calc.rangeBounds")
    {
        const auto range = rangeOf(str(0), str(1));
        Reference<css::sheet::XCellRangeAddressable> addressable(range, UNO_QUERY_THROW);
        return jsonBounds(addressable->getRangeAddress());
    }

    if (name == "calc.setRange")
    {
        if (args.array.size() < 3 || !args.array[2].isArray())
            throw std::runtime_error("setRange needs (sheet, addr, rows)");
        const JsonValue& jrows = args.array[2];
        const auto sheet = sheetByName(str(0));
        const auto range = rangeOf(sheet, str(1));
        const RangeSize size = checkedRangeSize(range);
        const bool expand = args.array.size() > 3 && args.array[3].kind == JsonValue::Kind::Bool && args.array[3].boolean;

        // Shape of the data: a scalar is repeated over the whole range; other data is cut to the range size, and
        // anything smaller than the range is written from its top-left cell (the rest of the range is left alone).
        bool hasValues = false;
        for (const auto& jrow : jrows.array)
        {
            if (!jrow.isArray())
                throw std::runtime_error("rows must be arrays");
            hasValues = hasValues || !jrow.array.empty();
        }
        if (!hasValues)
            return "true"; // nothing to write
        const auto& firstRow = jrows.array[0].array;
        const bool fill = expand && jrows.array.size() == 1 && firstRow.size() == 1;
        const sal_Int32 nRows = fill ? size.rows : static_cast<sal_Int32>(std::min<size_t>(jrows.array.size(), size.rows));

        const auto rowWidth = [&](sal_Int32 row) {
            return fill ? size.cols : static_cast<sal_Int32>(std::min<size_t>(jrows.array[row].array.size(), size.cols));
        };
        sal_Int32 cells = 0;
        bool ragged = false;
        const sal_Int32 firstWidth = rowWidth(0);
        for (sal_Int32 r = 0; r < nRows; ++r)
        {
            const sal_Int32 width = rowWidth(r);
            ragged = ragged || width != firstWidth;
            cells += width;
        }
        if (ragged && cells > 256)
            throw std::runtime_error("ragged range exceeds 256 cells");
        if (cells == 0)
            return "true";

        requireCommandUndo();
        requireUnprotected(sheet);
        requireRangeOnSheet(sheet, range);

        const auto forEachCell = [&](auto visit) {
            for (sal_Int32 r = 0; r < nRows; ++r)
            {
                const auto& row = jrows.array[fill ? 0 : r].array;
                const sal_Int32 width = rowWidth(r);
                for (sal_Int32 c = 0; c < width; ++c)
                    visit(c, r, row[fill ? 0 : c]);
            }
        };

        // Preflight every supplied cell before editing. A rectangle-wide cursor
        // does not catch all interior merged cells or array formulas.
        forEachCell([&](sal_Int32 c, sal_Int32 r, const JsonValue& value) {
            if (value.kind == JsonValue::Kind::Number)
            {
                if (!std::isfinite(value.number))
                    throw std::runtime_error("cell value must be finite");
            }
            else if (!value.isString() && value.kind != JsonValue::Kind::Null)
                throw std::runtime_error("a cell value must be a number, a string or null");

            requireStandaloneCell(sheet, range->getCellRangeByPosition(c, r, c, r));
            if (value.kind != JsonValue::Kind::Number
                && !Reference<css::text::XTextRange>(range->getCellByPosition(c, r), UNO_QUERY).is())
                throw std::runtime_error("cell does not support literal text");
        });

        forEachCell([&](sal_Int32 c, sal_Int32 r, const JsonValue& value) {
            const auto cell = range->getCellByPosition(c, r);
            if (value.kind == JsonValue::Kind::Number)
                cell->setValue(value.number);
            else
                Reference<css::text::XTextRange>(cell, UNO_QUERY_THROW)
                    ->setString(value.isString() ? utf8ToOUString(value.str) : rtl::OUString());
        });
        return "true";
    }

    if (name == "calc.pasteText")
    {
        // executeMethod("PasteText", [text]) on a spreadsheet. ONLYOFFICE drops the text into a
        // block whose top-left is the selection's top-left and whose size comes from the text
        // itself (newline -> row, tab -> column), so a multi-line paste can extend past the
        // selection. Unlike SetValue, the text is literal: a leading '=' stays text.
        const std::string text = str(0);
        const auto rows = splitPasteText(text);

        Reference<css::frame::XModel> model = sessionModel();
        Reference<css::sheet::XSpreadsheetView> view(model->getCurrentController(), UNO_QUERY_THROW);
        const auto sheet = Reference<css::sheet::XSpreadsheet>(view->getActiveSheet(), UNO_QUERY_THROW);

        // Destination top-left: the first cell of the current selection.
        const auto selection = model->getCurrentSelection();
        Reference<css::sheet::XCellRangeAddressable> selectionAddressable(selection, UNO_QUERY);
        if (!selectionAddressable.is() || Reference<css::sheet::XSheetCellRanges>(selection, UNO_QUERY).is())
            throw std::runtime_error("selection must be a single rectangular cell range");
        const auto origin = selectionAddressable->getRangeAddress();

        if (rows.empty())
        {
            // Empty input: no edit, therefore no Undo entry.
            return "true";
        }

        const sal_Int32 nRows = static_cast<sal_Int32>(rows.size());
        sal_Int32 nCols = 0;
        for (const auto& row : rows)
            nCols = std::max<sal_Int32>(nCols, static_cast<sal_Int32>(row.size()));
        const sal_Int64 cells = static_cast<sal_Int64>(nRows) * nCols;
        if (cells > kMaxRangeCells)
            throw std::runtime_error("paste is too large: more than " + std::to_string(kMaxRangeCells) + " cells");

        // Preflight the whole destination block against the sheet's real bounds.
        Reference<css::sheet::XCellRangeAddressable> sheetAddressable(sheet, UNO_QUERY_THROW);
        const auto max = sheetAddressable->getRangeAddress();
        if (origin.StartColumn + nCols - 1 > max.EndColumn || origin.StartRow + nRows - 1 > max.EndRow)
            throw std::runtime_error("paste does not fit on the sheet");

        // One Undo context for the whole paste. executeMethod does not open one (only
        // callCommand does), so the paste owns its context exactly like a command does.
        // With no context the paste cannot be rolled back, so refuse it before writing anything.
        if (!beginUndoContext())
            throw std::runtime_error("paste requires an unlocked command undo context");
        bool wrote = false;
        try
        {
            requireCommandUndo();
            requireUnprotected(sheet);
            const auto range = Reference<css::table::XCellRange>(sheet->getCellRangeByPosition(
                                   origin.StartColumn, origin.StartRow,
                                   origin.StartColumn + nCols - 1, origin.StartRow + nRows - 1),
                               UNO_QUERY_THROW);
            requireRangeOnSheet(sheet, range);

            // Preflight every supplied cell before editing: a rectangle-wide cursor does not catch
            // all interior merged cells or array formulas, so each supplied cell is checked.
            for (sal_Int32 r = 0; r < nRows; ++r)
            {
                for (std::size_t c = 0; c < rows[r].size(); ++c)
                {
                    requireStandaloneCell(sheet, range->getCellRangeByPosition(
                                                     static_cast<sal_Int32>(c), r, static_cast<sal_Int32>(c), r));
                    if (!Reference<css::text::XTextRange>(range->getCellByPosition(static_cast<sal_Int32>(c), r),
                                                          UNO_QUERY)
                             .is())
                        throw std::runtime_error("cell does not support literal text");
                }
            }

            // Write only the cells the text supplies. Ragged rows leave the rest untouched, and a
            // trailing empty cell (e.g. "a\t") is a real empty cell that clears the destination.
            for (sal_Int32 r = 0; r < nRows; ++r)
            {
                for (std::size_t c = 0; c < rows[r].size(); ++c)
                {
                    Reference<css::text::XTextRange>(range->getCellByPosition(static_cast<sal_Int32>(c), r),
                                                     UNO_QUERY_THROW)
                        ->setString(utf8ToOUString(rows[r][c]));
                    wrote = true;
                }
            }
        }
        catch (...)
        {
            // A failed rollback leaves the paste's edits behind; do not report the paste as a clean failure.
            if (!endUndoContext(true))
                throw std::runtime_error("paste failed and its undo rollback failed; the sheet may contain partial cells");
            throw;
        }
        if (!endUndoContext(false))
            throw std::runtime_error("paste was written but the undo context could not be closed");
        (void)wrote;
        return "true";
    }

    if (name == "writer.paragraphCount")
        return std::to_string(writerParagraphs().size());

    if (name == "writer.currentParagraph")
    {
        // ApiDocument.GetCurrentParagraph(): no edit, no Undo action. Writer only.
        if (args.array.size() != 0)
            throw std::runtime_error("currentParagraph takes no arguments");
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("the current paragraph is not available in Calc");
        return currentParagraphIndex(sessionKey);
    }

    if (name == "writer.selectParagraph")
    {
        // ApiParagraph.Select(): move the document selection to cover this paragraph (upstream
        // word/apiBuilder.js:12847 SelectAll + Document_SetThisElementCurrent). Moving the selection is
        // not an edit, so it must add no Undo action; the command context opened by CommandEngine::run
        // is empty and is dropped. Writer only.
        if (args.array.size() != 1 || args.array[0].kind != JsonValue::Kind::Number)
            throw std::runtime_error("selectParagraph needs one paragraph index");
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("paragraph selection is Writer-only");
        const size_t index = paragraphIndexArg(args.array[0]);
        const auto paras = writerParagraphs();
        Reference<css::frame::XController> controller = model->getCurrentController();
        if (!controller.is())
            throw std::runtime_error("the document has no controller");
        Reference<css::view::XSelectionSupplier> supplier(controller, UNO_QUERY);
        if (!supplier.is())
            throw std::runtime_error("the controller has no selection supplier");
        if (!supplier->select(Any(paras[index])))
            throw std::runtime_error("Writer did not accept the paragraph selection");
        return "true";
    }

    if (name == "writer.rangeSelect")
    {
        // ApiParagraph.GetRange(start, end).Select() (converterToOform ToFormsConverter.js:69,404; MLR-67):
        // move the live view selection onto the text between UTF-16 code units [start, end) of one body
        // paragraph. Not an edit, so it adds no Undo action. Offsets are validated against the writer text
        // length in UTF-16 code units (surrogate pairs count twice) -- the same unit JS indexes strings by.
        if (args.array.size() != 3 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number || args.array[2].kind != JsonValue::Kind::Number)
            throw std::runtime_error("rangeSelect needs a paragraph index, a start and an end");
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("paragraph range selection is Writer-only");
        const size_t index = paragraphIndexArg(args.array[0]);
        const auto paras = writerParagraphs();
        const Reference<css::text::XTextRange>& para = paras[index];
        const sal_Int32 length = para->getString().getLength();
        auto offset = [&](const JsonValue& v) -> sal_Int32 {
            const double d = v.number;
            if (!std::isfinite(d) || d < 0.0 || d != std::floor(d) || d > static_cast<double>(length))
                throw std::runtime_error("range selection offset out of range");
            return static_cast<sal_Int32>(d);
        };
        const sal_Int32 start = offset(args.array[1]);
        const sal_Int32 end = offset(args.array[2]);
        if (start > end)
            throw std::runtime_error("range selection start is after end");
        Reference<css::text::XText> body = writerBody();
        // Resolve the two UTF-16 offsets to cursor positions through the paragraph TEXT portions (a
        // character offset is not a cursor step: inline frames take a step with no character, surrogate
        // pairs take one step for two units). Then join them into one selection and verify the string.
        const auto bounds = paragraphRangeEndpoints(body, para, start, end);
        Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(bounds.first);
        cursor->gotoRange(bounds.second, true);
        // Prove before publishing: the selection must read back exactly the requested UTF-16 slice.
        if (cursor->getString() != para->getString().copy(start, end - start))
            throw std::runtime_error("could not resolve the paragraph range to the exact text");
        Reference<css::frame::XController> controller = model->getCurrentController();
        if (!controller.is())
            throw std::runtime_error("the document has no controller");
        Reference<css::view::XSelectionSupplier> supplier(controller, UNO_QUERY);
        if (!supplier.is() || !supplier->select(Any(Reference<css::text::XTextRange>(cursor, UNO_QUERY_THROW))))
            throw std::runtime_error("Writer did not accept the range selection");
        return "true";
    }

    if (name == "writer.paragraphRangeText")
    {
        // ApiParagraphRange.GetText(): the covered UTF-16 slice of one body paragraph. Read-only.
        if (args.array.size() != 3 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number || args.array[2].kind != JsonValue::Kind::Number)
            throw std::runtime_error("paragraphRangeText needs a paragraph index, a start and an end");
        const size_t index = paragraphIndexArg(args.array[0]);
        const auto paras = writerParagraphs();
        const ::rtl::OUString text = paras[index]->getString();
        const double length = static_cast<double>(text.getLength());
        const double start = args.array[1].number;
        const double end = args.array[2].number;
        if (!std::isfinite(start) || !std::isfinite(end) || start < 0.0 || end < start || end > length
            || start != std::floor(start) || end != std::floor(end))
            throw std::runtime_error("paragraph range offsets out of range");
        // An offset that splits a surrogate pair addresses half a character: refuse it here so GetText
        // and Select agree on which ranges exist (the cursor resolver refuses the same boundary).
        for (const double edge : {start, end})
        {
            const sal_Int32 i = static_cast<sal_Int32>(edge);
            if (i > 0 && i < text.getLength()
                && text[i - 1] >= 0xD800 && text[i - 1] <= 0xDBFF
                && text[i] >= 0xDC00 && text[i] <= 0xDFFF)
                throw std::runtime_error("range offset splits a surrogate pair");
        }
        return quoteJson(utf8FromOUString(text.copy(static_cast<sal_Int32>(start),
                                                    static_cast<sal_Int32>(end - start))));
    }

    if (name == "writer.searchAndReplace")
    {
        if (args.array.size() != 1 || !args.array[0].isObject() || args.array[0].object.size() != 3)
            throw std::runtime_error("SearchAndReplace expects exactly searchString, replaceString and matchCase");
        const JsonValue& properties = args.array[0];
        const JsonValue* search = properties.get("searchString");
        const JsonValue* replacement = properties.get("replaceString");
        const JsonValue* matchCase = properties.get("matchCase");
        if (!search || !search->isString() || search->str.empty() || !replacement || !replacement->isString()
            || !matchCase || matchCase->kind != JsonValue::Kind::Bool || !matchCase->boolean)
            throw std::runtime_error("SearchAndReplace expects a nonempty search string, a replacement string and matchCase: true");

        Reference<css::text::XTextDocument> doc(sessionModel(), UNO_QUERY_THROW);
        Reference<css::util::XReplaceable> replaceable(doc, UNO_QUERY_THROW);
        const auto descriptor = replaceable->createReplaceDescriptor();
        descriptor->setSearchString(utf8ToOUString(search->str));
        descriptor->setReplaceString(utf8ToOUString(replacement->str));
        descriptor->setPropertyValue(utf8ToOUString("SearchRegularExpression"), Any(false));
        descriptor->setPropertyValue(utf8ToOUString("SearchCaseSensitive"), Any(true));
        replaceable->replaceAll(Reference<css::util::XSearchDescriptor>(descriptor, UNO_QUERY_THROW));
        return "null";
    }

    if (name == "writer.paragraphText")
    {
        if (args.array.empty() || args.array[0].kind != JsonValue::Kind::Number)
            throw std::runtime_error("paragraphText needs an index");
        const auto paras = writerParagraphs();
        const double n = args.array[0].number;
        if (!(n >= 0.0) || n >= static_cast<double>(paras.size())) // also rejects NaN; the cast below is then defined
            throw std::runtime_error("paragraph index out of range");
        const size_t i = static_cast<size_t>(n);
        return quoteJson(utf8FromOUString(paras[i]->getString()));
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

    if (name == "writer.insertRuns")
    {
        // ONLYOFFICE WriteText-style insertion: a list of {text, props?} segments, applied at the caret
        // with per-segment character properties (ApiDocument.InsertContent, MLR-55). The optional 2nd and
        // 3rd arguments carry the detached paragraph's paragraph properties and paragraph-wide character
        // properties; both may be null. Calc has no run model.
        if ((args.array.size() != 1 && args.array.size() != 3) || !args.array[0].isArray())
            throw std::runtime_error("insertRuns expects (segments[, paraProps, charProps])");
        const JsonValue* paraProps = nullptr;
        if (args.array.size() == 3)
        {
            if (args.array[1].kind != JsonValue::Kind::Null && !args.array[1].isObject())
                throw std::runtime_error("insertRuns paragraph properties must be an object or null");
            paraProps = &args.array[1];
        }
        const JsonValue* charProps = args.array.size() == 3 ? &args.array[2] : nullptr;
        if (charProps && charProps->kind != JsonValue::Kind::Null && !charProps->isObject())
            throw std::runtime_error("insertRuns character properties must be an object or null");
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("text runs are Writer-only");
        insertRunsAtCaret(sessionKey, args.array[0], paraProps, charProps);
        return "true";
    }

    if (name == "writer.insertRunAt")
    {
        // ApiParagraph.AddElement(element, nPos) on a live paragraph: insert the run's text before the
        // child at nPos (nPos == count appends). Calc has no paragraph/run model.
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("text runs are Writer-only");
        return insertRunAtChild(sessionKey, args) ? "true" : "false";
    }

    if (name == "writer.removeChild")
    {
        // ApiParagraph.RemoveElement(nPos): empty one run-like portion. Writer only.
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("text runs are Writer-only");
        return removeParagraphChild(args) ? "true" : "false";
    }

    if (name == "writer.clearParagraphChildren")
    {
        // ApiParagraph.RemoveAllElements(): empty every run-like portion. Writer only.
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("text runs are Writer-only");
        return clearParagraphChildren(args) ? "true" : "false";
    }

    if (name == "writer.deleteParagraph")
    {
        // ApiParagraph.Delete(): remove the paragraph and its mark. Writer only.
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("paragraph deletion is Writer-only");
        return deleteParagraph(args) ? "true" : "false";
    }

    if (name == "writer.appendParagraph")
    {
        // ApiDocument.Push(detached paragraph): append one new paragraph at the body end. Writer only.
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("paragraph push is Writer-only");
        appendParagraph(sessionKey, args);
        return "true";
    }

    if (name == "writer.selectionText")
    {
        if (args.array.size() != 0)
            throw std::runtime_error("selectionText takes no arguments");
        return quoteJson(utf8FromOUString(writerSelection(sessionKey)->getString()));
    }

    if (name == "writer.paragraphChildCount")
    {
        // ApiParagraph.GetElementsCount(): the number of run-like portions in an indexed paragraph.
        if (args.array.size() != 1 || args.array[0].kind != JsonValue::Kind::Number)
            throw std::runtime_error("paragraphChildCount needs a paragraph index");
        const auto paras = writerParagraphs();
        const double n = args.array[0].number;
        if (!(n >= 0.0) || n >= static_cast<double>(paras.size()))
            throw std::runtime_error("paragraph index out of range");
        return std::to_string(writerParagraphChildren(paras[static_cast<size_t>(n)]).size());
    }

    if (name == "writer.paragraphChildText")
    {
        // ApiParagraph.GetElement(i).GetText(): the text of one run-like portion.
        if (args.array.size() != 2 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number)
            throw std::runtime_error("paragraphChildText needs (paragraphIndex, childIndex)");
        const auto paras = writerParagraphs();
        const double pn = args.array[0].number;
        if (!(pn >= 0.0) || pn >= static_cast<double>(paras.size()))
            throw std::runtime_error("paragraph index out of range");
        const auto children = writerParagraphChildren(paras[static_cast<size_t>(pn)]);
        const double cn = args.array[1].number;
        if (!(cn >= 0.0) || cn >= static_cast<double>(children.size()))
            throw std::runtime_error("child index out of range");
        return quoteJson(utf8FromOUString(children[static_cast<size_t>(cn)]->getString()));
    }

    if (name == "writer.getTextPr")
    {
        // Character-property READ. No edit, so it adds no Undo action; the command context opened by
        // CommandEngine::run is empty and is dropped. Writer only: Calc has no text-character model.
        if (args.array.size() != 1)
            throw std::runtime_error("getTextPr takes one target (null or {kind,index})");
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("text properties are Writer-only");
        return getTextPrJson(sessionKey, args.array[0]);
    }

    if (name == "writer.setTextPr")
    {
        // ONLYOFFICE ApiRange.SetTextPr / ApiTextPr setters: format the existing selection in place
        // with the same bounded property set as runs. One Undo comes from the command context.
        if (args.array.size() != 1 || !args.array[0].isObject())
            throw std::runtime_error("setTextPr expects one properties object");
        applyTextProperties(writerSelection(sessionKey), args.array[0]);
        return "true";
    }

    if (name == "writer.getCoreLanguage")
    {
        // ApiCore.GetLanguage(): the document metadata (dc:language), NOT the default style's proofing
        // CharLocale that executeMethod("GetDocumentLang") reports. Writer only (MLR-70).
        if (!args.array.empty())
            throw std::runtime_error("getCoreLanguage takes no arguments");
        const auto model = sessionModel();
        if (!Reference<css::text::XTextDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("ApiCore is Writer-only in this host");
        return quoteJson(formatLanguageTag(documentProperties(model)->getLanguage()));
    }

    if (name == "writer.setCoreLanguage")
    {
        // ApiCore.SetLanguage(tag): write the document metadata language and register a command-owned
        // XUndoAction for it, because LO records NO undo entry for a metadata-only change. The write is
        // deferred until after the action can be registered: capture the old Locale, require the open
        // command context, apply the new value, then add the action. If registering fails, restore the
        // captured value so a failed command cannot leave fr-FR behind (MLR-70).
        if (args.array.size() != 1 || !args.array[0].isString())
            throw std::runtime_error("setCoreLanguage expects one language tag");
        const auto model = sessionModel();
        if (!Reference<css::text::XTextDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("ApiCore is Writer-only in this host");
        const auto props = documentProperties(model);
        const css::lang::Locale before = props->getLanguage();
        const css::lang::Locale after = parseLanguageTag(args.array[0].str);
        // Equal metadata is a real no-op: no write and therefore no Undo entry (upstream also skips the
        // history push when the language is unchanged).
        if (before.Language == after.Language && before.Country == after.Country
            && before.Variant == after.Variant)
            return "true";
        requireCommandUndo();
        props->setLanguage(after);
        try
        {
            g_commandUndo->addUndoAction(
                new LanguageUndoAction(model, before, after));
        }
        catch (...)
        {
            // Recording failed: put the metadata back so the command's rollback is not hiding a change.
            try
            {
                props->setLanguage(before);
            }
            catch (const css::uno::Exception& e)
            {
                const std::string message =
                    ::rtl::OUStringToOString(e.Message, RTL_TEXTENCODING_UTF8).getStr();
                throw std::runtime_error("setCoreLanguage could not record undo and could not restore "
                                         "the previous language: " + message);
            }
            throw;
        }
        return "true";
    }

    if (name == "writer.find")
    {
        // ApiDocument.Search(sText, isMatchCase): a READ, no edit and no Undo action. Enumerates the body
        // hits ONCE, appends them to the command-owned vector, and returns the {first,count} id range so the
        // shim can build handles whose ids never alias an earlier search's hits.
        if (args.array.size() != 1 || !args.array[0].isObject())
            throw std::runtime_error("find expects one {text, matchCase} object");
        const JsonValue& spec = args.array[0];
        const JsonValue* text = spec.get("text");
        const JsonValue* matchCase = spec.get("matchCase");
        if (!text || !text->isString() || text->str.empty())
            throw std::runtime_error("search text must be a nonempty string");
        if (matchCase && matchCase->kind != JsonValue::Kind::Bool)
            throw std::runtime_error("search matchCase must be a boolean");
        const bool cs = matchCase && matchCase->boolean;
        std::size_t first = 0;
        const std::size_t count = findTextHits(text->str, cs, first);
        return "{\"first\":" + std::to_string(first) + ",\"count\":" + std::to_string(count)
            + ",\"generation\":" + std::to_string(g_searchGeneration) + "}";
    }

    if (name == "writer.searchHitText")
    {
        // ApiRange.GetText() for one hit of the command's search (vector lookup, no search).
        if (args.array.size() != 2 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number)
            throw std::runtime_error("searchHitText needs one integer id and its generation");
        const size_t index = searchHitIndex(args.array[0].number, args.array[1].number);
        return quoteJson(utf8FromOUString(g_searchHits[index].range->getString()));
    }

    if (name == "writer.searchHitSetTextPr")
    {
        // ApiRange.SetTextPr(ApiTextPr) / SetColor(...): format exactly one hit's range in place so
        // neighbouring text is untouched. Same char-property owner as writer.setTextPr; one Undo.
        if (args.array.size() != 3 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number || !args.array[2].isObject())
            throw std::runtime_error(
                "searchHitSetTextPr expects an integer id, its generation and one properties object");
        const size_t index = searchHitIndex(args.array[0].number, args.array[1].number);
        requireCommandUndo();
        applyTextProperties(g_searchHits[index].range, args.array[2]);
        return "true";
    }

    if (name == "writer.replaceTextSmart")
    {
        // Api.ReplaceTextSmart(arrayOfStrings) in Writer. The executeMethod route
        // (executeMethod("ReplaceTextSmart", ...)) is the ONE owner of the replacement logic in
        // document_bridge.cxx (MLR-73); the ApiDocument shim path delegates to it so both surfaces
        // share one measured implementation instead of two copies.
        return callDocumentMethod(sessionKey, "ReplaceTextSmart", argsJson);
    }

    if (name == "writer.insertTextForm")
    {
        // ApiDocument.InsertTextForm({placeholderFromSelection, keepSelectedTextInForm}) (converterToOform
        // ToFormsConverter.js:411; MLR-67). Replaces the live Writer selection with an inline
        // com.sun.star.text.ContentControl and returns {id, generation}. Measured 25.8.7.3: inserting a
        // control over a selection leaves the body text unchanged and (absorb=false) the control empty.
        if (args.array.size() != 1 || !args.array[0].isObject())
            throw std::runtime_error("insertTextForm expects one properties object");
        const JsonValue& spec = args.array[0];
        const JsonValue* phFromSel = spec.get("placeholderFromSelection");
        const JsonValue* keepSel = spec.get("keepSelectedTextInForm");
        if (phFromSel && phFromSel->kind != JsonValue::Kind::Bool)
            throw std::runtime_error("insertTextForm placeholderFromSelection must be a boolean");
        if (keepSel && keepSel->kind != JsonValue::Kind::Bool)
            throw std::runtime_error("insertTextForm keepSelectedTextInForm must be a boolean");
        // placeholderFromSelection=true needs the selected text BEFORE it is replaced; refuse it loudly
        // rather than silently dropping the caller's intent (no pinned caller uses it).
        if (phFromSel && phFromSel->boolean)
            throw std::runtime_error("insertTextForm placeholderFromSelection is not supported");
        const bool keep = keepSel && keepSel->boolean;
        Reference<css::frame::XModel> model = sessionModel();
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("InsertTextForm is Writer-only");
        requireCommandUndo();
        Reference<css::lang::XMultiServiceFactory> factory(model, UNO_QUERY_THROW);
        Reference<css::beans::XPropertySet> control(
            factory->createInstance("com.sun.star.text.ContentControl"), UNO_QUERY_THROW);
        // A text form is inherently a plain-text inline content control (upstream ApiFormBase.IsTextForm).
        control->setPropertyValue(utf8ToOUString("PlainText"), Any(true));
        Reference<css::text::XTextRange> selection = writerSelection(sessionKey);
        Reference<css::text::XText> body = writerBody();
        // Guard the destructive step: `selection` is cloned from the VIEW cursor's own XText, which can be
        // a header/footer/table-cell text, but the control is inserted through `body`. If the selection is
        // not in the body, setString("") below would delete out-of-body text, then insertTextContent would
        // throw -- and a plugin that catches the error would commit that deletion. Refuse before deleting.
        if (selection->getText() != body)
            throw std::runtime_error("InsertTextForm requires a selection in the document body");
        Reference<css::text::XTextContent> content(control, UNO_QUERY_THROW);
        // insertTextContent does NOT consume the covered text on its own (measured 25.8.7.3: an empty
        // control over "world" leaves the body text intact). keepSelectedTextInForm=true absorbs the
        // selected text INTO the control; false must REPLACE it, so delete the selection first and insert
        // the empty control at the collapsed caret.
        if (!keep)
            selection->setString(rtl::OUString());
        body->insertTextContent(selection, content, keep);
        g_textForms.push_back(TextFormHandle{control, g_searchGeneration});
        const size_t id = g_textForms.size() - 1;
        return "{\"id\":" + std::to_string(id) + ",\"generation\":"
            + std::to_string(g_searchGeneration) + "}";
    }

    if (name == "writer.textFormSetPlaceholder")
    {
        // ApiTextForm.SetPlaceholderText(sText) (upstream word/apiBuilder.js:28982, ApiFormBase). Written as
        // the control's own visible text (MLR-67 documented deviation: LO 25.8 does not persist a
        // PlaceholderDocPart set over UNO, so the placeholder IS the control content).
        if (args.array.size() != 3 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number || !args.array[2].isString())
            throw std::runtime_error("textFormSetPlaceholder expects an id, a generation and a string");
        const size_t index = textFormIndex(args.array[0].number, args.array[1].number);
        requireCommandUndo();
        Reference<css::text::XText> fieldText(g_textForms[index].props, UNO_QUERY_THROW);
        Reference<css::text::XTextCursor> tc = fieldText->createTextCursor();
        tc->gotoStart(false);
        tc->gotoEnd(true);
        // The selection spans the form's current contents, so replace=true overwrites them
        // (XSimpleText.insertString: false inserts AT the range start without deleting, so a second
        // SetPlaceholderText would otherwise concatenate). Placeholder must be the SOLE visible text.
        fieldText->insertString(Reference<css::text::XTextRange>(tc, UNO_QUERY_THROW),
                                utf8ToOUString(args.array[2].str), true);
        g_textForms[index].props->setPropertyValue(utf8ToOUString("ShowingPlaceHolder"), Any(true));
        return "true";
    }

    if (name == "writer.textFormGetPlaceholder")
    {
        // ApiTextForm.GetPlaceholderText() (upstream word/apiBuilder.js:29002): the control's visible text.
        if (args.array.size() != 2 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number)
            throw std::runtime_error("textFormGetPlaceholder needs an id and its generation");
        const size_t index = textFormIndex(args.array[0].number, args.array[1].number);
        Reference<css::text::XText> fieldText(g_textForms[index].props, UNO_QUERY_THROW);
        return quoteJson(utf8FromOUString(fieldText->getString()));
    }

    if (name == "writer.textFormSetKey")
    {
        // ApiTextForm.SetFormKey(sKey) (upstream word/apiBuilder.js:28577): store the key. LO's durable
        // per-control string slot is Tag; the key-sharing/sync model is not reproduced (MLR-67).
        if (args.array.size() != 3 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number || !args.array[2].isString())
            throw std::runtime_error("textFormSetKey expects an id, a generation and a string");
        const size_t index = textFormIndex(args.array[0].number, args.array[1].number);
        requireCommandUndo();
        g_textForms[index].props->setPropertyValue(utf8ToOUString("Tag"),
                                                  Any(utf8ToOUString(args.array[2].str)));
        return "true";
    }

    if (name == "writer.textFormGetKey")
    {
        // ApiTextForm.GetFormKey() (upstream word/apiBuilder.js:28557): the stored Tag ("" when unset).
        if (args.array.size() != 2 || args.array[0].kind != JsonValue::Kind::Number
            || args.array[1].kind != JsonValue::Kind::Number)
            throw std::runtime_error("textFormGetKey needs an id and its generation");
        const size_t index = textFormIndex(args.array[0].number, args.array[1].number);
        Any tag = g_textForms[index].props->getPropertyValue(utf8ToOUString("Tag"));
        rtl::OUString s;
        tag >>= s;
        return quoteJson(utf8FromOUString(s));
    }

    if (name == "writer.setParagraphTextPr")
    {
        // ApiParagraph.SetBold/SetColor/... (upstream word/apiBuilder.js:11761+): apply the character
        // properties to the WHOLE paragraph. Writing Char* on the paragraph's XPropertySet formats every
        // run and the paragraph mark in one write per property, and leaves a neighbouring paragraph
        // alone (measured 25.8.7.3: runs 100/12 -> 150/20, mark 150/20, next paragraph 100/12). Inside
        // the command context those writes coalesce into the one "Plugin command #1" Undo. MLR-51.
        if (args.array.size() != 2 || !args.array[0].isObject() || !args.array[1].isObject())
            throw std::runtime_error("setParagraphTextPr expects ({kind:'paragraph', index}, props)");
        const JsonValue& target = args.array[0];
        const JsonValue* kind = target.get("kind");
        const JsonValue* index = target.get("index");
        if (!kind || !kind->isString() || kind->str != "paragraph"
            || !index || index->kind != JsonValue::Kind::Number)
            throw std::runtime_error("setParagraphTextPr needs a paragraph target");
        const auto paragraphs = writerParagraphs();
        const double n = index->number;
        if (!(n >= 0.0) || n >= static_cast<double>(paragraphs.size()) || std::floor(n) != n)
            throw std::runtime_error("paragraph index out of range");
        Reference<css::beans::XPropertySet> set(paragraphs[static_cast<size_t>(n)], UNO_QUERY);
        if (!set.is())
            throw std::runtime_error("the paragraph does not support character properties");
        applyTextPropertySet(set, args.array[1]);
        return "true";
    }

    if (name == "writer.getParaProps")
    {
        if (args.array.size() != 1)
            throw std::runtime_error("getParaProps expects one target");
        return getParaPropsJson(paragraphPropertySet(sessionKey, args.array[0]));
    }
    if (name == "writer.setParaProps")
    {
        if (args.array.size() != 1)
            throw std::runtime_error("setParaProps expects one {target, props} object");
        const JsonValue* target = args.array[0].get("target");
        const JsonValue* props = args.array[0].get("props");
        if (!target || !props)
            throw std::runtime_error("setParaProps requires target and props");
        applyParagraphProperties(paragraphPropertySet(sessionKey, *target), *props);
        return "true";
    }
    if (name == "writer.getStyle")
    {
        // ApiDocument.GetStyle(name): resolve a named paragraph/character style, or null.
        if (args.array.size() != 1 || !args.array[0].isString())
            throw std::runtime_error("getStyle needs a style name");
        return getStyleJson(args.array[0].str);
    }
    if (name == "writer.createStyle")
    {
        // ApiDocument.CreateStyle({name,type}): idempotently create a paragraph/character style.
        if (args.array.size() != 1 || !args.array[0].isObject())
            throw std::runtime_error("createStyle needs one {name,type} object");
        const JsonValue& arg = args.array[0];
        const JsonValue* styleName = arg.get("name");
        const JsonValue* styleType = arg.get("type");
        if (!styleName || !styleName->isString() || styleName->str.empty())
            throw std::runtime_error("createStyle needs a nonempty name");
        if (!styleType)
            throw std::runtime_error("createStyle needs a type");
        return createStyleJson(styleName->str, *styleType);
    }
    if (name == "writer.setStyleBasedOn")
    {
        // ApiStyle.SetBasedOn: set the XStyle parent ("" clears); the parent must already exist.
        if (args.array.size() != 1 || !args.array[0].isObject())
            throw std::runtime_error("setStyleBasedOn needs one {name,basedOn} object");
        const JsonValue& arg = args.array[0];
        const JsonValue* styleName = arg.get("name");
        const JsonValue* basedOn = arg.get("basedOn");
        if (!styleName || !styleName->isString())
            throw std::runtime_error("setStyleBasedOn needs a name");
        if (!basedOn || !basedOn->isString())
            throw std::runtime_error("setStyleBasedOn needs a basedOn string");
        setStyleBasedOn(styleName->str, basedOn->str);
        return "true";
    }
    if (name == "writer.getStyleProps")
    {
        // ApiStyle.GetTextPr / GetParaPr: read the style object's own Char*/Para* values.
        if (args.array.size() != 1 || !args.array[0].isObject())
            throw std::runtime_error("getStyleProps needs one {name} object");
        const JsonValue* styleName = args.array[0].get("name");
        if (!styleName || !styleName->isString())
            throw std::runtime_error("getStyleProps needs a name");
        return getStylePropsJson(styleName->str);
    }
    if (name == "writer.setStyleProps")
    {
        // ApiStyle.SetTextPr / SetParaPr: edit the style's own Char*/Para* values.
        if (args.array.size() != 1 || !args.array[0].isObject())
            throw std::runtime_error("setStyleProps needs one {name,text?,para?} object");
        const JsonValue& arg = args.array[0];
        const JsonValue* styleName = arg.get("name");
        if (!styleName || !styleName->isString())
            throw std::runtime_error("setStyleProps needs a name");
        setStyleProps(styleName->str, arg);
        return "true";
    }
    throw std::runtime_error("unknown native operation: " + name);
}
catch (const css::uno::Exception& e)
{
    throw std::runtime_error(std::string("UNO error: ")
                             + ::rtl::OUStringToOString(e.Message, RTL_TEXTENCODING_UTF8).getStr());
}

// executeMethod("PasteText") on a Calc session, routed here from document_bridge.cxx so it shares
// the bounded cell writer and its guards. Args are the same JSON array executeMethod received.
std::string callCalcPasteText(const std::string& sessionKey, const std::string& argsJson)
try
{
    g_sessionKey = sessionKey;
    JsonValue args;
    if (!parseJson(argsJson, args) || !args.isArray() || args.array.empty() || !args.array[0].isString())
        throw std::runtime_error("PasteText expects a string argument");
    return nativeCall(sessionKey, "calc.pasteText", argsJson);
}
catch (const css::uno::Exception& e)
{
    throw std::runtime_error(std::string("UNO error: ")
                             + ::rtl::OUStringToOString(e.Message, RTL_TEXTENCODING_UTF8).getStr());
}

// Undo helpers used by CommandEngine. One command = one undo context with a unique title,
// so any number of native calls inside it revert with a single Undo. The unique title also
// removes the need to count undo actions (which stops growing at the undo limit).

bool commandOwnsUndoManager(const Reference<css::document::XUndoManager>& manager)
{
    return g_commandUndo == manager;
}

// Returns false when no context could be opened (no undo manager, or it is locked by a running
// command). A caller that mutates must then refuse the command: without a context, a failed command
// cannot be rolled back, so its edits would survive while the page reports an error.
bool beginUndoContext()
{
    g_commandTitle.clear();
    g_commandUndo.clear();
    // Search-hit handles live only inside the command that produced them (upstream ApiRange objects
    // are command-scoped). A new generation invalidates every saved id from earlier commands, so a stale
    // handle fails loudly instead of silently formatting whatever now sits at that id.
    ++g_searchGeneration;
    g_searchHits.clear();
    g_textForms.clear();
    try
    {
        Reference<css::document::XUndoManagerSupplier> supplier(sessionModel(), UNO_QUERY);
        if (!supplier.is())
            return false;
        const auto manager = supplier->getUndoManager();
        if (!manager.is() || manager->isLocked())
            return false;
        auto title = "Plugin command #" + std::to_string(++g_commandSeq);
        // An empty context is dropped. Keep its title distinct from the existing top action.
        if (manager->isUndoPossible() && manager->getCurrentUndoActionTitle() == utf8ToOUString(title))
            title = "Plugin command #" + std::to_string(++g_commandSeq);
        manager->enterUndoContext(utf8ToOUString(title));
        g_commandTitle = std::move(title);
        g_commandUndo = manager;
        return true;
    }
    catch (...)
    {
        // Treat an exception like an absent context. The caller refuses the command rather than
        // running an edit it could not roll back.
        logEvent("command", "undo-begin-failed", "command refused; no undo context");
        g_commandTitle.clear();
        g_commandUndo.clear();
        return false;
    }
}

// rollback = true: the command failed, revert whatever it changed (if it changed anything).
// Returns false when the context could not be closed, or the rollback could not be proven.
// The failure is logged; callers must not report success for a false return.
bool endUndoContext(bool rollback)
{
    if (!g_commandUndo.is())
        return true;
    const auto um = g_commandUndo;
    const auto title = g_commandTitle;
    g_commandTitle.clear();
    g_commandUndo.clear();
    // Release the command's hit ranges on BOTH the success and the rollback path.
    g_searchHits.clear();
    g_searchSession.clear();
    g_textForms.clear();
    try
    {
        um->leaveUndoContext(); // an empty context is dropped by LibreOffice
        if (!rollback)
            return true;
        if (um->isUndoPossible() && um->getCurrentUndoActionTitle() == utf8ToOUString(title))
        {
            Reference<css::view::XSelectionSupplier> controller;
            Any selection;
            std::optional<css::table::CellRangeAddress> address;
            try
            {
                const auto model = sessionModel();
                if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
                {
                    controller.set(model->getCurrentController(), UNO_QUERY);
                    if (controller.is())
                    {
                        selection = controller->getSelection();
                        address = selectionAddress(selection);
                    }
                }
            }
            catch (...)
            {
                // Selection is best effort. Rollback still owns the Undo entry.
            }

            um->undo();
            um->clearRedo();

            if (address && selectionAddress(controller->getSelection()) != address)
                controller->select(selection);
        }
        return true;
    }
    catch (const std::exception& e)
    {
        logEvent("command", "undo-failed", std::string(rollback ? "rollback" : "commit") + "|" + e.what());
        return false;
    }
    catch (const css::uno::Exception& e)
    {
        const std::string message = ::rtl::OUStringToOString(e.Message, RTL_TEXTENCODING_UTF8).getStr();
        logEvent("command", "undo-failed", std::string(rollback ? "rollback" : "commit") + "|" + message);
        return false;
    }
    catch (...)
    {
        logEvent("command", "undo-failed", std::string(rollback ? "rollback" : "commit") + "|unknown error");
        return false;
    }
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
