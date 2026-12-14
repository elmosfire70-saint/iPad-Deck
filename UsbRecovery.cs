// 등록한 iPad의 현재 USB 허브와 포트를 확인하고 그 포트만 재연결한다.
using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Win32.SafeHandles;

class UsbRecovery
{
    [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode)]
    static extern int CM_Locate_DevNodeW(out uint node, string id, uint flags);
    [DllImport("cfgmgr32.dll")]
    static extern int CM_Get_Parent(out uint parent, uint node, uint flags);
    [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode)]
    static extern int CM_Get_Device_IDW(uint node, StringBuilder id, uint size, uint flags);
    [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode)]
    static extern int CM_Get_DevNode_Registry_PropertyW(uint node, uint key, IntPtr type,
        out uint data, ref uint size, uint flags);
    [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode)]
    static extern int CM_Get_Device_Interface_ListW(ref Guid guid, string id, StringBuilder path,
        uint size, uint flags);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern SafeFileHandle CreateFileW(string path, uint access, uint share,
        IntPtr security, uint creation, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool DeviceIoControl(SafeFileHandle handle, uint code, uint[] input,
        uint size, [Out] uint[] output, uint length, out uint bytes, IntPtr overlapped);

    static int Main(string[] args)
    {
        if (args.Length != 1 || !Regex.IsMatch(args[0], @"^USB\\VID_05AC&PID_12AB\\[a-zA-Z0-9-]+$"))
            return 1;
        uint node, parent, port, size = 4;
        var id = new StringBuilder(256);
        var path = new StringBuilder(4096);
        var hub = new Guid("F18A0E88-C30C-11D0-8815-00A0C906BED8");
        if (CM_Locate_DevNodeW(out node, args[0], 0) != 0 ||
            CM_Get_Parent(out parent, node, 0) != 0 ||
            CM_Get_Device_IDW(parent, id, 256, 0) != 0 ||
            CM_Get_DevNode_Registry_PropertyW(node, 0x1D, IntPtr.Zero, out port, ref size, 0) != 0 ||
            port == 0 || port > 255 ||
            CM_Get_Device_Interface_ListW(ref hub, id.ToString(), path, 4096, 0) != 0 ||
            path.Length == 0) return 2;
#if CHECK_ONLY
        Console.WriteLine("Matched iPad port " + port);
        return 0;
#else
        using (var handle = CreateFileW(path.ToString(), 0x40000000, 3, IntPtr.Zero, 3, 0, IntPtr.Zero))
        {
            if (handle.IsInvalid) return Marshal.GetLastWin32Error();
            uint current, bytes;
            if (CM_Locate_DevNodeW(out current, args[0], 0) != 0 || current != node) return 3;
            // IOCTL_USB_HUB_CYCLE_PORT, USB_CYCLE_PORT_PARAMS
            var parameters = new uint[] {port, 0};
            return DeviceIoControl(handle, 0x220444, parameters, 8, parameters,
                8, out bytes, IntPtr.Zero) ? 0 : Marshal.GetLastWin32Error();
        }
#endif
    }
}
