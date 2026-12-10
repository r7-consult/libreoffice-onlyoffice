"""GDB probes for the Release OXT (Linux x86-64 SysV ABI); optional JNI trace calls HotSpot ps()."""
import gdb


class MessageProbe(gdb.Breakpoint):
    def __init__(self, symbol, label):
        super().__init__(symbol, internal=True)
        self.label = label

    def stop(self):
        label = self.label
        if label == 'log':
            # logEvent(const char* module, const char* event, const std::string& data)
            label = gdb.parse_and_eval('(char*)$rsi').string()
            if label not in ('disposed', 'hidden', 'init-data-failed', 'handshake'):
                return False
        pid, lwp, _ = gdb.selected_thread().ptid
        print(f'MESSAGE_TRACE pid={pid} lwp={lwp} event={label}', flush=True)
        if label in ('handleReady', 'handshake'):
            print(gdb.execute('bt 12', to_string=True), flush=True)
        return False


MessageProbe('pluginhost::WebHostLinux::onScriptMessage', 'script-message')
MessageProbe('pluginhost::ProtocolAdapter::onPageMessage', 'page-message')
MessageProbe('pluginhost::ProtocolAdapter::handleReady', 'handleReady')
MessageProbe('pluginhost::logEvent', 'log')

# In Java diagnostic mode, record Writer lifetime boundaries and ask the loaded
# HotSpot VM to print the selected thread's Java stack at a JNI-backed PaM call.
import os
import time

if os.environ.get('TRACE_WRITER_JNI') == '1':
    seen_java = set()
    bridge_entry = 'Java_com_sun_star_bridges_jni_1uno_JNI_1proxy_dispatch_1call'

    def arm_jni_return():
        # The PaM constructor is inside the cursor operation. Trace the *enclosing*
        # JNI dispatch back to its caller, not the return of the constructor.
        frame = gdb.newest_frame()
        while frame and frame.name() != bridge_entry:
            frame = frame.older()
        if frame is None or frame.older() is None:
            raise gdb.GdbError('Cannot identify enclosing JNI call and its return address')
        caller = frame.older()
        pc, sp = caller.pc(), int(caller.read_register('rsp'))
        t = gdb.selected_thread()
        doc = int(gdb.parse_and_eval('$rsi'))
        # The HotSpot stub is shared across calls. Require the exact returning LWP
        # and stack depth. Execution stops at the instruction *after* the call.
        bp = gdb.Breakpoint(f'*{pc:#x}', internal=True, temporary=True)
        bp.thread = t.global_num
        bp.condition = f'$rsp == {sp:#x}'
        tag = f'lwp={t.ptid[1]} doc={doc:#x} return_pc={pc:#x} caller_sp={sp:#x}'
        print(f'CURSOR_ENTRY {time.monotonic_ns()} {tag}', flush=True)
        bp.commands = ('silent\npython print(f"JNI_RETURN {time.monotonic_ns()} '
                       + tag + ' rax={int(gdb.parse_and_eval(\'$rax\')):#x}", flush=True)\ncontinue\n')

    class WriterProbe(gdb.Breakpoint):
        def stop(self):
            pid, lwp, _ = gdb.selected_thread().ptid
            if self.location == bridge_entry and (pid == lwp or lwp in seen_java):
                return False
            print(f'WRITER_TRACE {time.monotonic_ns()} pid={pid} lwp={lwp} {self.location} '
                  f'this={int(gdb.parse_and_eval("$rdi")):#x} arg2={int(gdb.parse_and_eval("$rsi")):#x}', flush=True)
            if self.location == bridge_entry:
                seen_java.add(lwp)
                return True
            if self.location.startswith('SwUnoInternalPaM') and pid != lwp and len(seen_java) < 12:
                bt = gdb.execute('bt 16', to_string=True)
                key = (lwp, int(gdb.parse_and_eval('$rsi')), bt.splitlines()[1])
                if 'JNI_1proxy_dispatch_1call' in bt and key not in seen_java:
                    seen_java.add(key)
                    print(bt, flush=True)
                    return True
            return False

    for func in ('SwXTextDocument::dispose', 'SwXTextDocument::Invalidate', 'SwDoc::~SwDoc',
                'SwUnoInternalPaM::SwUnoInternalPaM', bridge_entry):
        probe = WriterProbe(func, internal=True)
        if func.startswith('SwUnoInternalPaM') or func == bridge_entry:
            probe.commands = '''silent
printf "JAVA_TRACE starting HotSpot ps() on selected JNI caller\\n"
call (void) ps()
continue
'''
            if func.startswith('SwUnoInternalPaM') and os.environ.get('TRACE_WRITER_RETURN') == '1':
                probe.commands = probe.commands.replace('call (void) ps()', 'python arm_jni_return()\ncall (void) ps()')
