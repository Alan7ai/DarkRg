global using System;
global using System.Collections.Generic;
global using System.IO;
global using System.Linq;
global using System.Threading;
global using System.Threading.Tasks;
using System.Windows.Forms;

internal static class Entry
{
    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length != 0)
        {
            if (args is not ["--verify-package"]) return 2;
            try
            {
                new GameSession().Verify();
                return 0;
            }
            catch (Exception e)
            {
                Console.Error.WriteLine(e.Message);
                return 1;
            }
        }

        ApplicationConfiguration.Initialize();
        Application.Run(new PlayerWindow(new GameSession().Run));
        return 0;
    }
}
