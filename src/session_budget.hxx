#pragma once

// Creation budget of one browser session, independent of WebKit and UNO.
//
// A browser is created on first attach and again after its page failed to show even after the
// bounded load recovery. A broken data folder or plugin page must not recreate a browser on every
// attach, so failed creations are counted and the session is closed once the budget is spent.

namespace pluginhost
{
class SessionBudget
{
public:
    // Failed creations allowed for one session before it is closed. The first creation is expected;
    // two recreations cover a transient failure without churning a permanently broken page.
    static constexpr int kMaxFailures = 3;

    enum class Decision
    {
        Recreate,   // no browser yet, or the last one failed
        Closed,     // the budget is spent: report the failure and drop the session
        Reattached, // the browser is healthy: show it again without a reload
    };

    Decision attach(bool browserPresent)
    {
        if (browserPresent && !m_failed)
            return Decision::Reattached;
        return m_failures >= kMaxFailures ? Decision::Closed : Decision::Recreate;
    }

    // A constructed browser spends no budget.
    void created() { m_failed = false; }

    // The page of the last-created browser could not be shown: recovery is exhausted.
    // A second signal for the same browser does not spend the budget twice.
    void failed()
    {
        if (!m_failed)
            ++m_failures;
        m_failed = true;
    }

    int failures() const { return m_failures; }

private:
    int m_failures = 0;
    bool m_failed = false;
};
}
