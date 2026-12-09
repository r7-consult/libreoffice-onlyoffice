#pragma once

// Load/readiness state of one browser view, independent of any toolkit.
//
// Load events arrive asynchronously from the toolkit and can describe an earlier navigation or an
// earlier attempt. The owner passes each event's navigation URL and attempt number back in, and the
// state applies only events of the current attempt.
//
// Navigation is synchronous: start() clears readiness before the engine is asked to load, so a
// postMessage() issued right after navigate() is queued for the new page, never sent to the page
// being replaced.
//
// Recovery is bounded per shown URL by an explicit budget of loads: one additional load tolerates a
// transient renderer or load failure, and a repeating fault fails the session. The budget is reset
// only when a different URL is shown, so no load/crash cycle can churn a renderer forever.
//
// An attempt cannot finish before it started. WebKitGTK delivers a custom-scheme main-frame failure
// as `load-failed` during the STARTED phase, and the recovery load is requested from inside that
// handler. The failed attempt's own LOAD_FINISHED therefore arrives after the next attempt has
// already been numbered (measured live, stage 10b run 25.2.3.2.58GS: STARTED attempt=1, load-failed
// attempt=1, then FINISHED while the counter was already 2). `loaded()` must ignore a finish whose
// attempt never started, or a 404 is reported as a successful page load.

#include <string>

namespace pluginhost
{
class LoadState
{
public:
    enum class Action
    {
        Load,        // load(url) / load the same view again
        Failed,      // report the session failure
        Finished,    // a load finished; queued messages may be delivered
        Stale,       // an event of a superseded navigation or attempt
        Ignored,     // nothing to do
    };

    // Loads allowed per shown URL: the initial load plus one recovery load.
    static constexpr int kLoadsPerUrl = 2;

    bool start(const std::string& url)
    {
        if (url != m_currentUrl)
        {
            ++m_navigation;
            m_attempt = 0;
            m_loadsLeft = kLoadsPerUrl;
        }
        m_currentUrl = url;
        m_navigating = true;
        m_ready = false;
        m_started = false;
        return true;
    }

    // Hands out the next load attempt, or false when the budget for this URL is spent. The attempt
    // must be passed back to started/loaded/loadFailed/terminated.
    bool takeAttempt(std::string& url, int& attempt)
    {
        if (!m_navigating || m_ready || m_loadsLeft <= 0)
            return false;
        --m_loadsLeft;
        ++m_attempt;
        attempt = m_attempt;
        url = m_currentUrl;
        return true;
    }

    // The view is gone: every navigation ends, and the next one (a new view) starts afresh.
    void destroyed()
    {
        m_navigating = false;
        m_ready = false;
        m_started = false;
        ++m_navigation;
        m_attempt = 0;
        m_loadsLeft = kLoadsPerUrl;
    }

    // The engine refused the handed-out attempt: it is neither running nor retryable here. Only a
    // later start() (next panel attach) or a new view is a route back.
    void attemptRefused() { m_navigating = false; }

    Action started(const std::string& url, int attempt)
    {
        if (!current(url, attempt))
            return Action::Stale;
        m_started = true;
        m_ready = false;
        return Action::Ignored;
    }

    Action loaded(const std::string& url, int attempt)
    {
        if (!current(url, attempt))
            return Action::Stale;
        // The finish of an attempt that never started belongs to the previous (failed) attempt: the
        // recovery load was requested before this event arrived. Reporting it as loaded would make a
        // failed page look healthy.
        if (!m_started)
            return Action::Ignored;
        m_navigating = false;
        m_ready = true;
        return Action::Finished;
    }

    // A failed load or a renderer crash of the attempt being loaded: one more load if the budget
    // allows, otherwise the session fails. The recovery attempt is reserved here and numbered.
    Action loadFailed(std::string& url, int& attempt)
    {
        if (!current(url, attempt))
            return Action::Stale;
        return recover(url, attempt);
    }

    Action terminated(std::string& url, int& attempt)
    {
        if (!current(url, attempt))
            return Action::Stale;
        return recover(url, attempt);
    }

    // The renderer of a shown, idle page terminated. It is a new load of the same URL within the
    // same budget, so crashing again after the recovery load fails the session.
    Action readyCrash(int& attempt)
    {
        attempt = 0;
        if (!m_ready || m_navigating)
            return Action::Stale;
        m_ready = false;
        return recover(m_currentUrl, attempt);
    }

    bool ready() const { return m_ready; }
    bool navigating() const { return m_navigating; }
    int attempt() const { return m_attempt; }
    int loadsLeft() const { return m_loadsLeft; }
    unsigned navigation() const { return m_navigation; }
    const std::string& currentUrl() const { return m_currentUrl; }

private:
    bool current(const std::string& url, int attempt) const
    {
        return m_navigating && attempt == m_attempt && url == m_currentUrl;
    }

    Action recover(std::string& url, int& attempt)
    {
        m_ready = false;
        attempt = 0;
        if (m_loadsLeft <= 0)
        {
            m_navigating = false;
            return Action::Failed;
        }
        --m_loadsLeft;
        ++m_attempt;
        attempt = m_attempt;
        url = m_currentUrl;
        m_navigating = true;
        // The recovery load has been requested but has not started yet.
        m_started = false;
        return Action::Load;
    }

    std::string m_currentUrl;
    unsigned m_navigation = 0;
    int m_attempt = 0;
    int m_loadsLeft = kLoadsPerUrl;
    bool m_navigating = false;
    bool m_ready = false;
    bool m_started = false;
};
}
