#include "test_runner.hxx"

#include "bridge_native.hxx" // utf8ToOUString
#include "command_engine.hxx"
#include "host_service.hxx"
#include "mainthread.hxx"

#include <com/sun/star/beans/UnknownPropertyException.hpp>
#include <com/sun/star/beans/XIntrospectionAccess.hpp>
#include <com/sun/star/lang/IllegalArgumentException.hpp>
#include <com/sun/star/uno/RuntimeException.hpp>
#include <cppuhelper/supportsservice.hxx>

#include <cstdlib>
#include <cstring>
#include <exception>
#include <memory>
#include <string>

namespace pluginhost
{
using css::uno::Any;
using css::uno::Reference;
using css::uno::Sequence;
using css::uno::XComponentContext;
using css::uno::XInterface;

namespace
{
const char kServiceName[] = "org.example.pluginhost.TestRunner";
const char kPluginId[] = "__test__";

// Test builds only (PH_TEST_HOOKS). Release builds never create the service.
bool testServiceEnabled()
{
#ifdef PH_TEST_HOOKS
    const char* v = std::getenv("PLUGINHOST_TEST_SERVICE");
    return v && std::strcmp(v, "1") == 0;
#else
    return false;
#endif
}
}

TestRunner::TestRunner(const Reference<XComponentContext>& ctx)
    : m_xContext(ctx)
{
    // Without a panel nobody else sets the context, and the engine's bridge and active-document lookup need it.
    HostService::instance().setContextIfEmpty(ctx);
}

Reference<css::beans::XIntrospectionAccess> SAL_CALL TestRunner::getIntrospection()
{
    // No introspection: callers use hasMethod and invoke, which is how pyuno calls XInvocation objects.
    return Reference<css::beans::XIntrospectionAccess>();
}

Any SAL_CALL TestRunner::invoke(const OUString& aFunctionName, const Sequence<Any>& aParams,
                                Sequence<sal_Int16>& aOutParamIndex, Sequence<Any>& aOutParam)
{
    const Reference<XInterface> self(static_cast<cppu::OWeakObject*>(this));
    aOutParamIndex = Sequence<sal_Int16>();
    aOutParam = Sequence<Any>();
    if (aFunctionName != "run")
        throw css::lang::IllegalArgumentException(OUString("TestRunner: unknown method ") + aFunctionName, self, 0);
    if (aParams.getLength() != 2)
        throw css::lang::IllegalArgumentException(OUString("TestRunner.run takes (source, scopeJson)"), self, 0);

    OUString source;
    OUString scope;
    if (!(aParams[0] >>= source) || !(aParams[1] >>= scope))
        throw css::lang::IllegalArgumentException(OUString("TestRunner.run arguments must be strings"), self, 0);

    // This call arrives on a remote (URP) worker thread. QuickJS and the document need the main thread with the solar
    // mutex, as for a panel command, so the command runs there and this thread waits (src/mainthread.hxx). The lambda
    // owns copies of its inputs: it can outlive this call if the wait times out.
    const std::string sourceUtf8 = rtl::OUStringToOString(source, RTL_TEXTENCODING_UTF8).getStr();
    const std::string scopeUtf8 = rtl::OUStringToOString(scope, RTL_TEXTENCODING_UTF8).getStr();
    auto outcome = std::make_shared<CommandOutcome>();
    try
    {
        runOnMainThreadAndWait([outcome, sourceUtf8, scopeUtf8]() {
            // The test service has no panel document. Commands that need one fail in sessionModel().
            *outcome = CommandEngine::instance().run(kPluginId, std::string("test"), sourceUtf8, scopeUtf8);
        });
    }
    catch (const std::exception& e)
    {
        throw css::uno::RuntimeException(OUString("TestRunner.run: ") + utf8ToOUString(e.what()), self);
    }
    catch (const css::uno::Exception&)
    {
        throw; // already a UNO exception, the remote bridge can transport it
    }
    catch (...)
    {
        throw css::uno::RuntimeException(OUString("TestRunner.run: unknown exception"), self);
    }
    if (!outcome->ok)
        throw css::lang::IllegalArgumentException(OUString("TestRunner.run: ") + utf8ToOUString(outcome->error), self, 0);
    return Any(utf8ToOUString(outcome->resultJson));
}

void SAL_CALL TestRunner::setValue(const OUString& aPropertyName, const Any&)
{
    const Reference<XInterface> self(static_cast<cppu::OWeakObject*>(this));
    throw css::beans::UnknownPropertyException(OUString("TestRunner has no property ") + aPropertyName, self);
}

Any SAL_CALL TestRunner::getValue(const OUString& aPropertyName)
{
    const Reference<XInterface> self(static_cast<cppu::OWeakObject*>(this));
    throw css::beans::UnknownPropertyException(OUString("TestRunner has no property ") + aPropertyName, self);
}

sal_Bool SAL_CALL TestRunner::hasMethod(const OUString& aName)
{
    return aName == "run";
}

sal_Bool SAL_CALL TestRunner::hasProperty(const OUString&)
{
    return false;
}

sal_Bool SAL_CALL TestRunner::supportsService(const OUString& rServiceName)
{
    return cppu::supportsService(this, rServiceName);
}

OUString SAL_CALL TestRunner::getImplementationName()
{
    return getImplementationName_static();
}

Sequence<OUString> SAL_CALL TestRunner::getSupportedServiceNames()
{
    return getSupportedServiceNames_static();
}

OUString TestRunner::getImplementationName_static()
{
    return OUString(kServiceName);
}

Sequence<OUString> TestRunner::getSupportedServiceNames_static()
{
    // No brace initialiser: Sequence has an initializer_list constructor only in LIBO_INTERNAL_ONLY builds.
    Sequence<OUString> names(1);
    names.getArray()[0] = OUString(kServiceName);
    return names;
}

Reference<XInterface> SAL_CALL TestRunner::Create(const Reference<XComponentContext>& ctx)
{
    if (!testServiceEnabled())
        return Reference<XInterface>();
    return static_cast<cppu::OWeakObject*>(new TestRunner(ctx));
}
}
