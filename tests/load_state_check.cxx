// Executable transition check for the Linux webhost load state (src/load_state.hxx) and the
// session creation budget (src/session_budget.hxx). Each case is a defect expressed as a sequence
// of events.
#include "load_state.hxx"
#include "session_budget.hxx"

#include <iostream>
#include <string>
#include <type_traits>

namespace
{
using pluginhost::LoadState;
using pluginhost::SessionBudget;
using Action = LoadState::Action;
using Decision = SessionBudget::Decision;

int failures = 0;

// Requires a bool: an enum class silently converts to bool, so a bare Action would "pass".
template <typename T>
bool asBool(T value)
{
    static_assert(std::is_same<T, bool>::value, "CHECK needs a bool expression; compare with ==");
    return value;
}

// Sequence evaluation: the call happens exactly once, before the comparison.
#define EQ(actual, expected) \
    ([&]() { \
        const auto value_ = (actual); \
        return asBool(value_ == (expected)); \
    }())

#define CHECK(condition) \
    do \
    { \
        if (!asBool(condition)) \
        { \
            std::cerr << "load_state_check: failed: " #condition " (line " << __LINE__ << ")\n"; \
            ++failures; \
        } \
    } while (false)

const std::string kPage = "https://hello.plugin.invalid/index.html";
const std::string kOther = "https://hello.plugin.invalid/other.html";

// Everything the owner needs for a renderer event: the URL and attempt the toolkit reports.
struct Event
{
    std::string url;
    int attempt = 0;
};

struct Attempt
{
    std::string url;
    int number = 0;
};

Attempt take(LoadState& s)
{
    Attempt a;
    if (!s.takeAttempt(a.url, a.number))
        a.number = 0;
    return a;
}

// Finding 1: navigate() while ready kept the state ready, so postMessage() reached the old page.
void readinessClearsSynchronously()
{
    LoadState s;
    s.start(kPage);
    Attempt a = take(s);
    CHECK(a.number == 1 && a.url == kPage);
    CHECK(!s.ready());
    CHECK(EQ(s.started(kPage, a.number), Action::Ignored));
    CHECK(EQ(s.loaded(kPage, a.number), Action::Finished));
    CHECK(s.ready());
    s.start(kOther);
    CHECK(!s.ready());
    CHECK(EQ(s.loaded(kPage, 1), Action::Stale)); // late LOAD_FINISHED of the replaced page
    CHECK(!s.ready());
    Attempt b = take(s);
    CHECK(b.number == 1 && b.url == kOther); // a new navigation gets a fresh budget
    CHECK(s.loadsLeft() == 1);
    CHECK(EQ(s.started(kOther, b.number), Action::Ignored));
    CHECK(EQ(s.loaded(kOther, b.number), Action::Finished));
    CHECK(s.ready());
}

// Finding 3: the "reload once" flag was cleared on every LOAD_FINISHED, so a repeating fault
// reloaded forever. The load budget is now per URL and cannot be refilled by load events.
void recoveryIsBoundedPerUrl()
{
    LoadState s;
    s.start(kPage);
    Attempt first = take(s);
    CHECK(EQ(s.started(kPage, first.number), Action::Ignored));
    std::string url = kPage;
    int attempt = first.number;
    CHECK(EQ(s.terminated(url, attempt), Action::Load));
    CHECK(s.loadsLeft() == 0);
    CHECK(url == kPage);
    CHECK(EQ(s.started(url, attempt), Action::Ignored));
    CHECK(EQ(s.loaded(url, attempt), Action::Finished)); // the recovery load completed
    CHECK(s.ready());
    Attempt none = take(s);
    CHECK(none.number == 0); // the navigation is complete; nothing more is handed out
    int reloaded = 0;
    CHECK(EQ(s.readyCrash(reloaded), Action::Failed)); // crashing again cannot refill the budget
    CHECK(reloaded == 0);
}

// Finding 2: a failed load requeued its URL, but nothing ever started it again.
void loadFailureEitherRecoversOrFails()
{
    LoadState s;
    s.start(kPage);
    Attempt a = take(s);
    std::string url = kPage;
    int attempt = a.number;
    CHECK(EQ(s.loadFailed(url, attempt), Action::Load));
    CHECK(attempt == 2);
    CHECK(url == kPage);
    CHECK(EQ(s.loadFailed(url, attempt), Action::Failed));
    CHECK(!s.navigating());
    CHECK(!s.ready());
    Attempt none = take(s);
    CHECK(none.number == 0);
}

// A resource error inside a page arrives as LOAD_FINISHED, not LOAD_FAILED: the page stays ready.
void loadFinishedStaysReady()
{
    LoadState s;
    s.start(kPage);
    Attempt a = take(s);
    CHECK(EQ(s.started(kPage, a.number), Action::Ignored));
    CHECK(EQ(s.loaded(kPage, a.number), Action::Finished));
    CHECK(s.ready());
    std::string url = kPage;
    int attempt = a.number;
    CHECK(EQ(s.loadFailed(url, attempt), Action::Stale));
}

// A page can fail without ever getting past STARTED: WebKitGTK reports a custom-scheme main-frame
// failure as LOAD_FAILED during the STARTED phase (measured live, stage 10b run 25.2.3.2.58GS).
// The recovery load is requested from inside that handler, so the failed attempt's own
// LOAD_FINISHED arrives after the counter already numbers the recovery attempt. Reporting it as
// loaded turned a 404 into "webhost|loaded" and left the recovery attempt unresolved forever, so
// the failure page and the resource-failed report never ran.
void finishBeforeStartIsNotLoaded()
{
    LoadState s;
    s.start(kPage);
    Attempt a = take(s); // attempt 1
    CHECK(EQ(s.started(kPage, a.number), Action::Ignored));
    std::string url = kPage;
    int attempt = a.number;
    CHECK(EQ(s.loadFailed(url, attempt), Action::Load)); // recovery reserved and numbered
    CHECK(attempt == 2);
    // The failed attempt's own LOAD_FINISHED arrives now; the handler can only name attempt 2.
    CHECK(EQ(s.loaded(kPage, 2), Action::Ignored));
    CHECK(!s.ready()); // a 404 is never a healthy page
    // The recovery load starts and fails again: the budget is spent and the session fails.
    CHECK(EQ(s.started(kPage, 2), Action::Ignored));
    std::string url2 = kPage;
    int attempt2 = 2;
    CHECK(EQ(s.loadFailed(url2, attempt2), Action::Failed));
    CHECK(!s.navigating());
}

// Finding 4: the false `loaded` log came from a LOAD_FINISHED that immediately started a pending
// navigation. A replacement navigation makes that event stale, so it can never be reported as loaded.
void supersededEventsAreStale()
{
    LoadState s;
    s.start(kPage);
    Attempt a = take(s);
    s.start(kOther);
    CHECK(EQ(s.loaded(kPage, a.number), Action::Stale));
    std::string url = kPage;
    int attempt = a.number;
    CHECK(EQ(s.loadFailed(url, attempt), Action::Stale));
    CHECK(EQ(s.terminated(url, attempt), Action::Stale));
    CHECK(EQ(s.started(kPage, a.number), Action::Stale));
    CHECK(!s.ready());
    CHECK(s.navigating());
    Attempt b = take(s);
    CHECK(EQ(s.started(kOther, b.number), Action::Ignored));
    CHECK(EQ(s.loaded(kOther, b.number), Action::Finished));
    CHECK(s.ready());
}

// An event of an attempt that is no longer current is stale and must not spend the budget.
void nonCurrentAttemptEventsAreStale()
{
    LoadState s;
    s.start(kPage);
    Attempt a = take(s);
    std::string url = kPage;
    int attempt = a.number;
    CHECK(EQ(s.terminated(url, attempt), Action::Load));
    CHECK(s.loadsLeft() == 0);
    CHECK(EQ(s.terminated(url, a.number), Action::Stale)); // the first attempt's late event
    CHECK(s.loadsLeft() == 0);
    CHECK(EQ(s.terminated(url, attempt), Action::Failed)); // the recovery attempt itself crashed
}

// A crash of a shown page keeps its URL: one reload, then the failure is reported.
void readyPageCrashReloadsOnce()
{
    LoadState s;
    s.start(kPage);
    Attempt a = take(s);
    CHECK(EQ(s.started(kPage, a.number), Action::Ignored));
    CHECK(EQ(s.loaded(kPage, a.number), Action::Finished));
    int attempt = 0;
    CHECK(EQ(s.readyCrash(attempt), Action::Load));
    CHECK(attempt == 2);
    CHECK(EQ(s.started(kPage, attempt), Action::Ignored));
    CHECK(EQ(s.loaded(kPage, attempt), Action::Finished));
    CHECK(EQ(s.readyCrash(attempt), Action::Failed));
    CHECK(attempt == 0);
    CHECK(!s.ready());
    CHECK(s.currentUrl() == kPage);
    CHECK(s.navigation() == 1); // no new navigation: the crash stayed within this URL's budget
}

// The engine refusing an attempt must not hand the same attempt out again, nor loop.
void refusedAttemptIsNotRepeated()
{
    LoadState s;
    s.start(kPage);
    int attempt = 0;
    CHECK(EQ(s.readyCrash(attempt), Action::Stale)); // nothing is shown yet
    CHECK(take(s).number == 1);
    s.attemptRefused();
    Attempt none = take(s);
    CHECK(none.number == 0);
    CHECK(EQ(s.loaded(kPage, 1), Action::Stale));
}
}

// Finding 7: sessions were never dropped, and a permanently failing page would recreate the
// browser on every attach. The budget closes the session instead of churning.
void sessionClosesAfterBoundedFailures()
{
    SessionBudget b;
    CHECK(EQ(b.attach(false), Decision::Recreate)); // first attach
    b.created();
    CHECK(EQ(b.attach(true), Decision::Reattached));
    b.failed();
    CHECK(EQ(b.failures(), 1));
    CHECK(EQ(b.attach(false), Decision::Recreate));
    b.created();
    b.failed();
    CHECK(EQ(b.attach(false), Decision::Recreate));
    b.created();
    b.failed();
    CHECK(EQ(b.attach(false), Decision::Closed)); // budget spent: fail closed
    CHECK(EQ(b.attach(false), Decision::Closed));
}

// A duplicate failure signal of the same browser spends the budget once, and a successful
// recreation resets "the last browser failed".
void duplicateFailureIsCountedOnce()
{
    SessionBudget b;
    b.created();
    b.failed();
    b.failed();
    CHECK(EQ(b.failures(), 1));
    // The failed browser object is still present until the next attach; presence alone must not
    // report it healthy or the bounded recreate path never runs.
    CHECK(EQ(b.attach(true), Decision::Recreate));
    CHECK(EQ(b.attach(false), Decision::Recreate));
    b.created();
    CHECK(EQ(b.attach(true), Decision::Reattached));
    CHECK(EQ(b.failures(), 1));
}

// A browser that vanished (engine shut down) is recreated; it is not a closed session.
void missingBrowserIsRecreated()
{
    SessionBudget b;
    b.created();
    CHECK(EQ(b.attach(false), Decision::Recreate));
    CHECK(EQ(b.failures(), 0));
}

int main()
{
    readinessClearsSynchronously();
    recoveryIsBoundedPerUrl();
    loadFailureEitherRecoversOrFails();
    loadFinishedStaysReady();
    supersededEventsAreStale();
    nonCurrentAttemptEventsAreStale();
    readyPageCrashReloadsOnce();
    refusedAttemptIsNotRepeated();
    finishBeforeStartIsNotLoaded();
    sessionClosesAfterBoundedFailures();
    duplicateFailureIsCountedOnce();
    missingBrowserIsRecreated();
    if (failures != 0)
        return 1;
    std::cout << "load_state_check: PASS\n";
    return 0;
}
