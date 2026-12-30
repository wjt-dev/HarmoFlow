import SwiftUI

@main
struct NativeApplication: App {
    var body: some Scene {
        WindowGroup { ContentView() }
    }
}

struct ContentView: View {
    @AppStorage("hf.v1.packed") private var state_packed: Int = 0
    private var value_remaining: String { "还差 " + String((12 - state_packed)) + " 件" }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 12) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(verbatim: "本箱容量 12 件").font(.subheadline).foregroundStyle(.secondary)
                        Text(verbatim: value_remaining)
                            .font(.largeTitle.weight(.semibold)).monospacedDigit()
                            .accessibilityIdentifier("remaining")
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding().background(.thinMaterial, in: RoundedRectangle(cornerRadius: 18))
                    Button {
                        state_packed = min(12, state_packed + 2)
                    } label: {
                        HStack(spacing: 12) {
                            Image(systemName: "plus").accessibilityHidden(true)
                            Text(verbatim: "装入两件")
                            Spacer()
                        }.frame(minHeight: 36)
                    }
                    .buttonStyle(.bordered).controlSize(.large)
                    .accessibilityIdentifier("addPair")
                    Button {
                        state_packed = max(0, state_packed - 2)
                    } label: {
                        HStack(spacing: 12) {
                            Image(systemName: "minus").accessibilityHidden(true)
                            Text(verbatim: "取出两件")
                            Spacer()
                        }.frame(minHeight: 36)
                    }
                    .buttonStyle(.bordered).controlSize(.large)
                    .accessibilityIdentifier("takePair")
                    Button {
                        state_packed = 0
                    } label: {
                        HStack(spacing: 12) {
                            Image(systemName: "arrow.counterclockwise").accessibilityHidden(true)
                            Text(verbatim: "清零")
                            Spacer()
                        }.frame(minHeight: 36)
                    }
                    .buttonStyle(.bordered).controlSize(.large)
                    .accessibilityIdentifier("clear")
                }.padding()
            }
            .navigationTitle(Text(verbatim: "装箱计数"))
        }.tint(.indigo)
    }
}
