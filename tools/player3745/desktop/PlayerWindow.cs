using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class PlayerNotice : Exception
{
    internal PlayerNotice(string message) : base(message) { }
}

internal sealed class PlayerWindow : Form
{
    private readonly Func<Action<string, int>, CancellationToken, Task> run;
    private readonly CancellationTokenSource cancellation = new();
    private readonly Bitmap? artwork;
    private readonly Button close;
    private readonly Label status;
    private bool running, started, launched, failed;
    private int progress;

    internal PlayerWindow(Func<Action<string, int>, CancellationToken, Task> run)
    {
        this.run = run;
        Text = "Dark 单人冒险";
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.None;
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(640, 354);
        DoubleBuffered = true;
        BackColor = Color.FromArgb(21, 17, 15);
        ForeColor = Color.FromArgb(242, 226, 201);
        Font = new Font("Microsoft YaHei UI", 11);
        using var stream = typeof(PlayerWindow).Assembly.GetManifestResourceStream("ThreePathsWide.png");
        if (stream != null)
        {
            using var source = Image.FromStream(stream);
            artwork = new Bitmap(source);
        }

        close = new Button
        {
            Text = "×", AccessibleName = "关闭", Bounds = new Rectangle(588, 14, 36, 34),
            FlatStyle = FlatStyle.Flat, Font = new Font("Segoe UI", 15),
            BackColor = BackColor, ForeColor = ForeColor, Cursor = Cursors.Hand,
            UseVisualStyleBackColor = false, TabStop = false
        };
        close.FlatAppearance.BorderColor = Color.FromArgb(142, 104, 68);
        close.FlatAppearance.MouseOverBackColor = Color.FromArgb(84, 54, 35);
        close.Click += (_, _) => Close();
        Controls.Add(close);
        status = new Label
        {
            Text = "正在准备游戏…", Bounds = new Rectangle(36, 263, 490, 42),
            TextAlign = ContentAlignment.MiddleLeft, UseMnemonic = false,
            AccessibleRole = AccessibleRole.StatusBar
        };
        Controls.Add(status);
    }

    protected override async void OnShown(EventArgs e)
    {
        base.OnShown(e);
        if (started || IsDisposed) return;
        started = running = true;
        var token = cancellation.Token;
        try
        {
            var report = new Progress<(string text, int value)>(update =>
            {
                if (!running || launched || token.IsCancellationRequested || IsDisposed) return;
                if (update.value == 100)
                {
                    launched = true;
                    Hide();
                    return;
                }
                if (update.value is >= 0 and < 100) progress = update.value;
                if (!string.IsNullOrWhiteSpace(update.text)) status.Text = update.text;
                Invalidate();
            });
            IProgress<(string, int)> sink = report;
            await Task.Run(() => run((text, value) => sink.Report((text, value)), token), token);
        }
        catch (Exception ex)
        {
            if (!token.IsCancellationRequested && !IsDisposed)
            {
                failed = true;
                status.Text = ex is PlayerNotice notice && !string.IsNullOrWhiteSpace(notice.Message)
                    ? notice.Message : "游戏遇到问题。请关闭此窗口，稍后重新打开游戏。";
                status.SetBounds(ScaleX(36), ScaleY(254), ScaleX(568), ScaleY(89));
                status.TextAlign = ContentAlignment.MiddleCenter;
                Invalidate();
                if (!Visible) Show();
            }
        }
        finally
        {
            running = false;
            if (!failed && !IsDisposed) Close();
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        base.OnFormClosing(e);
        if (!running) return;
        e.Cancel = true;
        if (cancellation.IsCancellationRequested) return;
        close.Enabled = false;
        status.Text = "正在关闭…";
        cancellation.Cancel();
    }

    private int ScaleX(int x) => x * ClientSize.Width / 640;
    private int ScaleY(int y) => y * ClientSize.Height / 354;

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        g.ScaleTransform(ClientSize.Width / 640f, ClientSize.Height / 354f);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        if (artwork != null) g.DrawImage(artwork, new Rectangle(0, 0, 640, 246));
        using var shade = new LinearGradientBrush(new Rectangle(0, 139, 640, 109),
            Color.FromArgb(0, BackColor), BackColor, LinearGradientMode.Vertical);
        shade.WrapMode = WrapMode.TileFlipY;
        g.FillRectangle(shade, 0, 141, 640, 106);
        using var copper = new Pen(Color.FromArgb(158, 116, 74));
        using var gold = new SolidBrush(Color.FromArgb(238, 198, 139));
        using var ivory = new SolidBrush(ForeColor);
        using var centered = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
        using var title = new Font("SimSun", 26, FontStyle.Bold, GraphicsUnit.Pixel);
        g.DrawString(failed ? "暂 时 无 法 继 续" : "单 人 冒 险", title, ivory, new RectangleF(178, 199, 284, 46), centered);
        foreach (int side in new[] { -1, 1 })
        {
            int x = 320 + side * (failed ? 146 : 98);
            g.DrawLine(copper, x + side * 10, 222, x + side * 82, 222);
            g.FillPolygon(gold, new Point[] { new(x, 217), new(x + 4, 222), new(x, 227), new(x - 4, 222) });
        }
        if (!failed)
        {
            using var percent = new Font("Georgia", 18, GraphicsUnit.Pixel);
            using var track = new SolidBrush(Color.FromArgb(76, 60, 44));
            centered.Alignment = StringAlignment.Far;
            g.DrawString($"{progress}%", percent, gold, new RectangleF(530, 263, 76, 42), centered);
            g.FillRectangle(track, 38, 315, 564, 3);
            g.FillRectangle(gold, 38, 315, 564 * progress / 100f, 3);
        }
        g.DrawRectangle(copper, 1, 1, 638, 352);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            artwork?.Dispose();
            cancellation.Dispose();
        }
        base.Dispose(disposing);
    }
}
